#!/usr/bin/env python3
"""axtest - the Axiom test runner (T005).

Discovers tests under <root>/tests, runs the compiler under test and the programs it produces as
binary subprocesses, and compares exit codes and raw output bytes with the expectations written in
the test files. Python 3 standard library only. Full documentation: tests/README.md.

This file is written once: every test kind and directive the later tasks need is already here
(ADR-0005 section 2). Later tasks add test files, never edit the runner.

T437a (ADR-0041 §4/§6) added, without changing any result: the sound per-test result cache
(tools/axtest_cache.py; `--cache-dir`, `--no-cache`, `--gate`, `--verify-sample`, `CACHED n` line), recorded
durations with longest-first scheduling, `--baseline <file>`, and selection by `--id-file`, `--affected` and
`--smoke` (tools/axtest_affected.py, tests/smoke.list, tools/affected_map.txt). The per-task QA gate runs all
of it in one command: tools/taskgate.py.

Exit status: 0 no FAIL, 1 at least one FAIL (XPASS, CRASH and TIMEOUT count as FAIL), 2 usage error.
The last line of the normal output is `TOTAL n PASS p FAIL f SKIP s XFAIL x`
(with --json the JSON document goes to stdout and that line to stderr).
"""

import argparse
import concurrent.futures
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import axtest_cache  # noqa: E402  (T437a: result cache, ADR-0041 section 4)
import hostenv  # noqa: E402  (T651c: what differs between Windows and Linux hosts)
try:   # T780: free-RAM probe and peak-RSS query shared with the self-build driver (tools/bootstrap.py)
    import bootstrap  # noqa: E402
except ImportError:   # a copy of the runner modules without the rest of tools/: no memory data, no memory limit
    bootstrap = None

# ----------------------------------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------------------------------

# The internal-compiler-error banner (SPEC-03 AXS-SEM-082). A compiler crash is recognised by a line
# of the compiler's stderr that starts with this text, NOT by exit code 3 alone, because a test
# program may legitimately exit with 3. The exact text is fixed by T009/T016; if it changes, this is
# the only place to edit.
ICE_BANNER_RE = re.compile(rb"^(?:error: )?internal compiler error", re.IGNORECASE | re.MULTILINE)

# Interpreter limit diagnostics (SPEC-03 AXS-SEM-090/091): `run --interp` exits 124 and prints a
# diagnostic whose code starts with this prefix. Such a run is TIMEOUT, not FAIL.
INTERP_LIMIT_EXIT = 124
INTERP_LIMIT_CODE_PREFIX = b"AX_DRIVER_INTERP_"

DEFAULT_TIMEOUT = 10.0
KINDS = ("run", "ui", "golden", "diff", "exec")
MODES = ("interp", "native")
STATES = ("PASS", "FAIL", "SKIP", "XFAIL", "XPASS", "CRASH", "TIMEOUT")
# Sibling extensions of x.ax that are not golden files.
NON_GOLDEN_EXT = {"ax", "test", "md", "txt", "c", "h", "py", "toml", "json", "csv", "bak", "tmp"}
SKIP_DIRS = {"fixtures", "__pycache__"}

TASK_ID_RE = re.compile(r"^T\d+[a-z]?$")
HEADER_DIRECTIVE_RE = re.compile(r"^//[ \t]*([a-z][a-z0-9-]*):[ \t]?(.*)$")
MANIFEST_DIRECTIVE_RE = re.compile(r"^([a-z][a-z0-9-]*):[ \t]?(.*)$")
ANNOTATION_RE = re.compile(r"//~(?P<mark>\^*|\?)[ \t]*(?P<sev>ERROR|WARN)[ \t]+(?P<code>[A-Z][A-Z0-9_]*)")

# directive name -> "single" (at most once) or "multi" (may repeat; see Test.* accessors)
DIRECTIVES = {
    "test": "single",
    "exit": "single",
    "modes": "single",
    "target": "single",
    "timeout": "single",
    "input": "single",
    "cmd": "single",
    "native-after": "single",
    "xfail": "single",
    "stdout-file": "single",
    "stdout": "multi",
    "stderr": "multi",
    "stdout-contains": "multi",
    "stderr-contains": "multi",
    "stdin": "multi",
    "flags": "multi",
    "args": "multi",
    "env": "multi",
    "skip-unless": "multi",
    "requires": "multi",
    "emit": "multi",
    "nocache": "single",        # T437a: never cache this test (S4)
    "cache-inputs": "multi",    # T437a: every input of a `cmd:` test (paths relative to the root)
}


class Outcome:
    """The result of one test entry: a state and a one-line message."""

    __slots__ = ("state", "msg", "detail", "rc", "tail", "peak")

    def __init__(self, state, msg="", detail=""):
        self.state = state
        self.msg = msg
        self.detail = detail
        self.peak = 0       # T780: peak RSS in bytes of the heaviest process of this entry (0: unknown / not run)
        self.rc = None      # T449d: exit status of the last process of a failing entry (None: none ran / unknown)
        self.tail = None    # T449d: last lines of that process's stderr+stdout (see failure_tail)


def passed(msg=""):
    return Outcome("PASS", msg)


def failed(msg, detail=""):
    return Outcome("FAIL", msg, detail)


def skipped(reason):
    return Outcome("SKIP", reason)


def static_skip(reason):
    """A run function that skips without calling the compiler (marked for the cache)."""
    def fn():
        return skipped(reason)
    fn._static_skip = True
    return fn


def read_windows_only(path):
    """`tests/windows-only.list` (T651i): `<pattern> | <reason>` per line, `#` comments. The pattern is matched against
    the test id and against `<id> [<mode>]` (fnmatch, case sensitive; `[` is literal when written `[[]`).
    A line without a reason is an error: no test is skipped without one."""
    rules = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            pat, sep, reason = line.partition("|")
            if not sep or not pat.strip() or not reason.strip():
                raise ValueError("%s:%d: expected `<pattern> | <reason>`" % (path, n))
            rules.append((pat.strip(), reason.strip()))
    return rules


_TLS = threading.local()   # per worker thread: the `--dep-file` sink of the test group being run


# ----------------------------------------------------------------------------------------------
# Byte helpers
# ----------------------------------------------------------------------------------------------

def decode_escapes(text):
    """Decode a directive value (`\\n \\r \\t \\0 \\\\ \\xHH \\u{H..}`) to bytes.

    `\\xHH` is one raw byte (so an invalid UTF-8 sequence can be expressed); every other character
    is encoded as UTF-8. Raises ValueError for an unknown or malformed escape.
    """
    out = bytearray()
    i = 0
    n = len(text)
    simple = {"n": b"\n", "r": b"\r", "t": b"\t", "0": b"\x00", "\\": b"\\", "'": b"'", '"': b'"'}
    while i < n:
        c = text[i]
        if c != "\\":
            out += c.encode("utf-8", "surrogatepass")
            i += 1
            continue
        if i + 1 >= n:
            raise ValueError("trailing backslash")
        e = text[i + 1]
        if e in simple:
            out += simple[e]
            i += 2
        elif e == "x":
            h = text[i + 2:i + 4]
            if len(h) != 2 or not re.fullmatch(r"[0-9a-fA-F]{2}", h):
                raise ValueError("bad \\x escape")
            out.append(int(h, 16))
            i += 4
        elif e == "u":
            m = re.match(r"\{([0-9a-fA-F]{1,6})\}", text[i + 2:])
            if not m:
                raise ValueError("bad \\u{...} escape")
            cp = int(m.group(1), 16)
            if cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
                raise ValueError("\\u{...} is not a Unicode scalar value")
            out += chr(cp).encode("utf-8")
            i += 2 + m.end()
        else:
            raise ValueError("unknown escape \\" + e)
    return bytes(out)


def render(data, limit=160):
    """Printable, single-line rendering of bytes for messages."""
    s = data.decode("utf-8", "backslashreplace")
    s = s.replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
    if len(s) > limit:
        s = s[:limit] + "..."
    return s


def hexs(data):
    return " ".join("%02x" % b for b in data)


def byte_diff(expected, actual, what):
    """Message describing the first difference between two byte strings, with a hex window."""
    n = 0
    m = min(len(expected), len(actual))
    while n < m and expected[n] == actual[n]:
        n += 1
    lo = max(0, n - 6)
    return (
        "%s differs at byte %d (expected %d bytes, got %d bytes)\n"
        "    expected: %s | hex %s\n"
        "    actual:   %s | hex %s"
        % (
            what, n, len(expected), len(actual),
            render(expected[lo:n + 16], 80), hexs(expected[lo:n + 16]),
            render(actual[lo:n + 16], 80), hexs(actual[lo:n + 16]),
        )
    )


def is_crash_status(rc):
    """An exit status that means the process died (signal, access violation, abort)."""
    return rc is not None and (rc < 0 or rc >= 0xC0000000)


# ----------------------------------------------------------------------------------------------
# Subprocess helper
# ----------------------------------------------------------------------------------------------

class Proc:
    __slots__ = ("rc", "out", "err", "timed_out", "spawn_error", "cmd")

    def __init__(self, cmd):
        self.cmd = cmd
        self.rc = None
        self.out = b""
        self.err = b""
        self.timed_out = False
        self.spawn_error = None


def kill_tree(p):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        else:
            import signal
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    except Exception:
        pass
    try:
        p.kill()
    except Exception:
        pass


def available_ram_bytes():
    """Free physical RAM now (bytes) or None when unknown (`bootstrap.available_physical_bytes`)."""
    return bootstrap.available_physical_bytes() if bootstrap is not None else None


def _note_peak(p):
    """T780: fold the peak RSS (max(PeakWorkingSetSize, PeakPagefileUsage), ADR-0064 D1) of a finished child into the
    entry being executed by this worker thread. Unknown counts as 0 (`hostenv.peak_bytes`)."""
    pk = hostenv.peak_bytes(p)
    if pk > getattr(_TLS, "peak_bytes", 0):
        _TLS.peak_bytes = pk


def run_proc(cmd, timeout, cwd, stdin=None, env=None):
    """Run cmd with binary pipes. stdin None means no input (closed); bytes are sent."""
    res = Proc(cmd)
    kwargs = dict(stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(cwd), env=env)
    if os.name != "nt":
        kwargs["start_new_session"] = True
    try:
        p = hostenv.Popen(cmd, **kwargs)
    except OSError as e:
        res.spawn_error = str(e)
        return res
    try:
        res.out, res.err = p.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(p)
        res.timed_out = True
        try:
            res.out, res.err = p.communicate(timeout=5)
        except Exception:
            res.out, res.err = b"", b""
    res.rc = p.returncode
    _TLS.last_proc = res
    _note_peak(p)
    return res


def native_path(text):
    """Windows Python given an MSYS/Git-Bash path (`/d/dir/x.exe`, as `bash tools/ci.sh` passes it)
    converts it to `D:/dir/x.exe`; every other path is returned unchanged."""
    if os.name == "nt":
        m = re.match(r"^/([A-Za-z])(/.*)?$", text)
        if m:
            return "%s:%s" % (m.group(1).upper(), m.group(2) or "/")
    return text


_PYMODULE_MEMO = {}


def python_module_available(name):
    """`skip-unless: pymodule <name>` (T461c): is the module findable by this very interpreter?

    `cmd:` python steps run under `sys.executable` (see `resolve_exec_tokens`), the interpreter that runs the
    runner, so `importlib.util.find_spec` here answers for the steps too. Checked once per run per name; a dotted
    name imports its parents (find_spec semantics), and any error while looking counts as absent."""
    if name not in _PYMODULE_MEMO:
        import importlib.util
        try:
            _PYMODULE_MEMO[name] = importlib.util.find_spec(name) is not None
        except (ImportError, ValueError, AttributeError):
            _PYMODULE_MEMO[name] = False
    return _PYMODULE_MEMO[name]


def exe_cmd(path):
    """Command prefix for an executable or a Python script (stub compilers in self-tests)."""
    p = str(path)
    if p.lower().endswith(".py"):
        return [sys.executable, p]
    return [p]


def resolve_exec_tokens(tokens, root):
    """First token of an exec manifest command: python, scripts, extensionless executables."""
    if not tokens:
        return tokens
    first = tokens[0]
    if first in ("python", "python3"):
        return [sys.executable] + tokens[1:]
    if first.lower().endswith(".py"):
        return [sys.executable, first] + tokens[1:]
    if ("/" in first or "\\" in first) and not os.path.isabs(first):
        cand = Path(root) / first
        if cand.exists():
            return [str(cand)] + tokens[1:]
        if Path(str(cand) + ".exe").exists():
            return [str(cand) + ".exe"] + tokens[1:]
    elif os.path.isabs(first) and not os.path.exists(first) and os.path.exists(first + ".exe"):
        return [first + ".exe"] + tokens[1:]
    return tokens


# ----------------------------------------------------------------------------------------------
# Test model and discovery
# ----------------------------------------------------------------------------------------------

class Test:
    def __init__(self, tid, kind, path, input_path):
        self.id = tid                    # display id: path relative to tests/ with forward slashes
        self.kind = kind                 # run | ui | golden | diff | exec | None (when erroneous)
        self.path = path                 # file (.ax / .test) or project directory
        self.input = input_path          # what is passed to the compiler (file or project dir)
        self.dirs = {}                   # name -> list of (lineno, raw value)
        self.errors = []                 # directive problems -> the test FAILs
        self.annotations = []            # ui: (file_rel|None, severity, code, line|None)
        self.golden_exts = []            # golden: extensions to compare/bless
        # parsed values
        self.exit_code = None
        self.timeout = None
        self.modes = None
        self.target = None
        self.xfail = None                # (task, reason)
        self.native_after = None
        self.stdout_file = None
        self.stdout = None
        self.stderr = None
        self.stdout_contains = []
        self.stderr_contains = []
        self.stdin = None
        self.flags = []
        self.args = []
        self.env = {}
        self.skip_unless = []            # (what, name)
        self.requires = []
        self.cmd = None
        self.input_override = None
        self.nocache = False
        self.cache_inputs = []

    def has_directive(self, name, value=None):
        for _ln, raw in self.dirs.get(name, []):
            if value is None or raw.strip() == value:
                return True
        return False


def split_header(data):
    """Leading `//` lines of an .ax file as (lineno, name, raw value) directive candidates."""
    found = []
    for i, line in enumerate(data.split(b"\n"), 1):
        if line.endswith(b"\r"):
            line = line[:-1]
        if not line.startswith(b"//"):
            break
        text = line.decode("utf-8", "replace")
        m = HEADER_DIRECTIVE_RE.match(text)
        if m and m.group(1) in DIRECTIVES:
            found.append((i, m.group(1), m.group(2)))
    return found


def split_manifest(data, errors):
    found = []
    for i, line in enumerate(data.split(b"\n"), 1):
        if line.endswith(b"\r"):
            line = line[:-1]
        text = line.decode("utf-8", "replace")
        if not text.strip() or text.lstrip().startswith("#"):
            continue
        m = MANIFEST_DIRECTIVE_RE.match(text)
        if not m or m.group(1) not in DIRECTIVES:
            errors.append("line %d: not a known `name: value` directive: %s" % (i, text.strip()[:60]))
            continue
        found.append((i, m.group(1), m.group(2)))
    return found


def collect_annotations(data, rel, errors):
    """Inline `//~ ERROR CODE`, `//~^ WARN CODE`, `//~? ERROR CODE` annotations of one source."""
    result = []
    text = data.decode("utf-8", "replace")
    for ln, line in enumerate(text.split("\n"), 1):
        pos = 0
        while True:
            idx = line.find("//~", pos)
            if idx < 0:
                break
            m = ANNOTATION_RE.match(line, idx)
            if not m:
                errors.append("%s line %d: malformed annotation (expected `//~ ERROR CODE`, "
                              "`//~^ WARN CODE` or `//~? ERROR CODE`)" % (rel or "file", ln))
                pos = idx + 3
                continue
            mark = m.group("mark")
            sev = "error" if m.group("sev") == "ERROR" else "warning"
            if mark == "?":
                target = None
            else:
                target = ln - len(mark)
                if target < 1:
                    errors.append("%s line %d: `//~^` points before the first line" % (rel or "file", ln))
                    target = 1
            result.append((rel, sev, m.group("code"), target))
            pos = m.end()
    return result


def parse_directives(test, found):
    """Fill the typed fields of `test` from raw (lineno, name, value) triples."""
    for ln, name, raw in found:
        test.dirs.setdefault(name, []).append((ln, raw))

    def err(ln, msg):
        test.errors.append("line %d: %s" % (ln, msg))

    for name, kind in DIRECTIVES.items():
        occ = test.dirs.get(name, [])
        if kind == "single" and len(occ) > 1:
            err(occ[1][0], "duplicate `%s:` directive" % name)

    def first(name):
        occ = test.dirs.get(name)
        return occ[0] if occ else None

    v = first("test")
    if v:
        k = v[1].strip()
        if k in KINDS or k == "helper":
            test.kind = k
        else:
            err(v[0], "unknown test kind `%s` (expected one of %s)" % (k, ", ".join(KINDS)))
    v = first("exit")
    if v:
        try:
            test.exit_code = int(v[1].strip(), 0)
        except ValueError:
            err(v[0], "`exit:` needs an integer, got `%s`" % v[1].strip())
    v = first("timeout")
    if v:
        try:
            test.timeout = float(v[1].strip())
            if test.timeout <= 0:
                raise ValueError
        except ValueError:
            err(v[0], "`timeout:` needs a positive number of seconds, got `%s`" % v[1].strip())
    v = first("modes")
    if v:
        modes = v[1].split()
        bad = [m for m in modes if m not in MODES]
        if bad or not modes:
            err(v[0], "`modes:` takes `interp` and/or `native`, got `%s`" % v[1].strip())
        else:
            test.modes = modes
    v = first("target")
    if v:
        test.target = v[1].strip() or None
    v = first("input")
    if v:
        test.input_override = v[1].strip()
    v = first("cmd")
    if v:
        test.cmd = v[1]
    v = first("native-after")
    if v:
        t = v[1].strip()
        if TASK_ID_RE.match(t):
            test.native_after = t
        else:
            err(v[0], "`native-after:` needs a task id such as T033, got `%s`" % t)
    v = first("xfail")
    if v:
        m = re.match(r"^(T\d+[a-z]?)[ \t]+(\S.*)$", v[1].strip())
        if m:
            test.xfail = (m.group(1), m.group(2).strip())
        else:
            err(v[0], "`xfail:` needs `<task-id> <reason>`, got `%s`" % v[1].strip())
    v = first("stdout-file")
    if v:
        sf = v[1].strip()
        if sf:
            test.stdout_file = sf
        else:
            err(v[0], "`stdout-file:` needs a path")

    def joined(name):
        occ = test.dirs.get(name)
        if not occ:
            return None
        buf = b""
        for ln, raw in occ:
            try:
                buf += decode_escapes(raw)
            except ValueError as e:
                err(ln, "`%s:` %s" % (name, e))
        return buf

    test.stdout = joined("stdout")
    test.stderr = joined("stderr")
    test.stdin = joined("stdin")
    for name, attr in (("stdout-contains", "stdout_contains"), ("stderr-contains", "stderr_contains")):
        for ln, raw in test.dirs.get(name, []):
            try:
                getattr(test, attr).append(decode_escapes(raw))
            except ValueError as e:
                err(ln, "`%s:` %s" % (name, e))
    for name, attr in (("flags", "flags"), ("args", "args")):
        for ln, raw in test.dirs.get(name, []):
            try:
                getattr(test, attr).extend(shlex.split(raw))
            except ValueError as e:
                err(ln, "`%s:` %s" % (name, e))
    for ln, raw in test.dirs.get("env", []):
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", raw.strip())
        if m:
            test.env[m.group(1)] = m.group(2)
        else:
            err(ln, "`env:` needs NAME=value, got `%s`" % raw.strip())
    for ln, raw in test.dirs.get("skip-unless", []):
        m = re.match(r"^(tool|feature|pymodule|runner)[ \t]+(\S+)$", raw.strip())
        if m and (m.group(1) != "pymodule" or re.match(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$", m.group(2))) \
                and (m.group(1) != "runner" or m.group(2) == "linux"):
            test.skip_unless.append((m.group(1), m.group(2)))
        else:
            err(ln, "`skip-unless:` needs `tool <name>`, `feature <name>`, `pymodule <dotted.name>` or `runner linux`, "
                "got `%s`"
                % raw.strip())
    for ln, raw in test.dirs.get("requires", []):
        r = raw.strip()
        if r:
            test.requires.append(r)
        else:
            err(ln, "`requires:` needs a name")
    if test.dirs.get("nocache"):
        test.nocache = True
    for ln, raw in test.dirs.get("cache-inputs", []):
        try:
            test.cache_inputs.extend(shlex.split(raw))
        except ValueError as e:
            err(ln, "`cache-inputs:` %s" % e)
    for ln, raw in test.dirs.get("emit", []):
        for ext in raw.split():
            if re.fullmatch(r"[a-z][a-z0-9_]*", ext) and ext not in NON_GOLDEN_EXT:
                test.golden_exts.append(ext)
            else:
                err(ln, "`emit:` takes emitter names (golden file extensions), got `%s`" % ext)


def read_file(path):
    with open(path, "rb") as f:
        return f.read()


def make_test(tid, path, kind_hint=None):
    """Build the Test for one .ax file, .test manifest or project directory."""
    rel_posix = tid
    if path.is_dir():
        main = path / "src" / "main.ax"
        t = Test(tid, None, path, path)
        if not main.is_file():
            t.errors.append("project directory has no src/main.ax (directives are read from it)")
            return t
        data = read_file(main)
        parse_directives(t, split_header(data))
        if t.input_override:
            t.input = path / t.input_override
        if t.kind == "ui":
            for f in sorted(path.rglob("*.ax")):
                rel = f.relative_to(path).as_posix()
                t.annotations.extend(collect_annotations(read_file(f), rel, t.errors))
        return t
    t = Test(tid, None, path, path)
    data = read_file(path)
    if path.suffix == ".test":
        t.kind = "exec"
        parse_directives(t, split_manifest(data, t.errors))
        if t.kind != "exec":
            t.errors.append("a `.test` manifest is always of kind exec")
            t.kind = "exec"
        if t.cmd is None:
            t.errors.append("manifest has no `cmd:` line")
        return t
    parse_directives(t, split_header(data))
    if t.input_override:
        t.input = path.parent / t.input_override
    if t.kind is None and not t.errors:
        t.errors.append("missing `// test: <kind>` directive "
                        "(use `// test: helper` for a source file that is not a test)")
    if t.kind == "ui":
        t.annotations.extend(collect_annotations(data, None, t.errors))
    if t.kind == "golden":
        for sib in sorted(path.parent.glob(path.stem + ".*")):
            ext = sib.suffix[1:]
            if sib != path and ext and ext not in NON_GOLDEN_EXT and sib.stem == path.stem:
                t.golden_exts.append(ext)
        t.golden_exts = sorted(set(t.golden_exts))
    return t


def discover(tests_dir):
    """All tests under tests_dir, sorted by id. A directory with axiom.toml is one project test."""
    tests = []
    if not tests_dir.is_dir():
        return tests
    for dirpath, dirnames, filenames in os.walk(str(tests_dir)):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        here = Path(dirpath)
        if "axiom.toml" in filenames and here != tests_dir:
            dirnames[:] = []
            tid = here.relative_to(tests_dir).as_posix()
            tests.append(make_test(tid, here))
            continue
        for fn in sorted(filenames):
            if fn.endswith(".ax") or fn.endswith(".test"):
                p = here / fn
                tid = p.relative_to(tests_dir).as_posix()
                t = make_test(tid, p)
                if t.kind == "helper" and not t.errors:
                    continue
                tests.append(t)
    tests.sort(key=lambda t: t.id)
    return tests


# ----------------------------------------------------------------------------------------------
# Execution
# ----------------------------------------------------------------------------------------------

class Observed:
    """What a run variant produced (after compilation succeeded)."""

    def __init__(self, rc, out, err, cmd):
        self.rc = rc
        self.out = out
        self.err = err
        self.cmd = cmd


class Entry:
    """One reported line: a test (or one mode of it) with a callable producing its Outcome."""

    def __init__(self, test, label, run=None, preset=None):
        self.test = test
        self.label = label
        self.run = run
        self.preset = preset
        # a skip decided before running (no compiler call): never part of a cache record
        self.static_skip = bool(getattr(run, "_static_skip", False))
        self.cached = False

    @property
    def name(self):
        return self.test.id + (" [%s]" % self.label if self.label else "")


class Runner:
    def __init__(self, opts):
        self.root = Path(native_path(opts.root)).resolve()
        self.compiler = self._locate(opts.compiler)
        self.build_dir = self._locate(opts.build_dir) if opts.build_dir else self.compiler.parent
        self.timeout_scale = opts.timeout_scale
        self.exclude_requires = set(opts.exclude_requires or [])
        self.exe_suffix = opts.exe_suffix
        self.std_root_args = self._std_root_args(opts.std_root)
        self._features = None
        # T651i: by default the list applies on hosts other than Windows only
        listed = opts.windows_only_list
        if listed is None and not hostenv.WINDOWS and (self.root / "tests" / "windows-only.list").is_file():
            listed = str(self.root / "tests" / "windows-only.list")
        self.windows_only = read_windows_only(native_path(listed)) if listed else None

    # -- configuration helpers --------------------------------------------------------------

    def _locate(self, text):
        """A relative path is taken from the current directory if it exists there, else from the
        root (the default `build/axiom0.exe` is relative to the root)."""
        p = Path(native_path(text))
        if p.is_absolute():
            return p
        if (Path.cwd() / p).exists():
            return (Path.cwd() / p).resolve()
        return self.root / p

    def _std_root_args(self, std_root):
        """`--std-root <dir>` is passed when given explicitly, or when the default `std` exists
        (before std/ exists no compiler could use it, and passing it would only break option
        parsing of a compiler that predates T060)."""
        if std_root is not None:
            return ["--std-root", std_root]
        if (self.root / "std").is_dir():
            return ["--std-root", "std"]
        return []

    def compiler_cmd(self, *args):
        args = [str(a) for a in args]
        sink = getattr(_TLS, "dep_sink", None)
        if sink is not None and args and args[0] in ("run", "build", "check", "inspect"):
            # T437a: ask the compiler for the files it loaded (`--dep-file`, ADR-0041 S2)
            dep = os.path.join(sink["dir"], "deps%d.txt" % len(sink["files"]))
            sink["files"].append(dep)
            args = [args[0], "--dep-file=" + dep] + args[1:]
        return exe_cmd(self.compiler) + args

    @property
    def features(self):
        """Capability names advertised by `<compiler> --features` (one per line). A missing,
        failing or non-answering compiler advertises nothing: never an error."""
        if self._features is None:
            feats = set()
            try:
                r = run_proc(self.compiler_cmd("--features"), 20, self.root)
                if r.spawn_error is None and not r.timed_out and r.rc == 0:
                    for line in r.out.decode("utf-8", "replace").splitlines():
                        line = line.strip()
                        if line and not line.startswith("#"):
                            feats.add(line.split()[0].rstrip(":,"))
            except Exception:
                feats = set()
            self._features = feats
        return self._features

    def step_timeout(self, test):
        t = test.timeout if test.timeout else DEFAULT_TIMEOUT
        return t * self.timeout_scale

    def input_arg(self, test):
        """The path given to the compiler: relative to the root with forward slashes if possible."""
        p = Path(test.input)
        try:
            return p.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return str(p)

    def common_flags(self, test, extra=()):
        flags = list(self.std_root_args)
        if test.target:
            flags += ["--target", test.target]
        flags += test.flags
        flags += list(extra)
        return flags

    def program_env(self, test):
        env = dict(os.environ)
        if 'AXIOM_STD' not in env and os.path.isdir('std'):
            env['AXIOM_STD'] = 'std'
        # T548a: children that run their own sub-commands (cmd: oracles) scale their inner timeouts too
        env['AXTEST_TIMEOUT_SCALE'] = repr(float(self.timeout_scale))
        if not test.env:
            return env
        env.update(test.env)
        return env


    # -- skip logic common to all kinds -----------------------------------------------------

    def windows_only_skip(self, name):
        for pat, reason in self.windows_only or ():
            if fnmatch.fnmatchcase(name, pat):
                return "windows-only: " + reason
        return None

    def common_skip(self, test):
        listed = self.windows_only_skip(test.id)
        if listed:
            return listed
        for r in test.requires:
            if r in self.exclude_requires:
                return "requires %s (excluded for this compiler)" % r
        for what, name in test.skip_unless:
            if what == "tool" and shutil.which(name) is None:
                return "tool %s not found" % name
            if what == "feature" and name not in self.features:
                return "compiler lacks feature %s" % name
            if what == "pymodule" and not python_module_available(name):
                return "python module %s not importable" % name
            if what == "runner" and not hostenv.linux_runner():
                return "no Linux runner (%s)" % hostenv.linux_runner().reason
        return None

    def native_skip(self, test):
        """Why the built program of `test` cannot run on this host (None: it can)."""
        if hostenv.is_linux_target(test.target):
            runner = hostenv.linux_runner()
            if not runner:
                return "no Linux runner (%s)" % runner.reason
        elif hostenv.is_windows_target(test.target) and not hostenv.WINDOWS:
            return "no Windows runner"
        return None

    # -- entries ----------------------------------------------------------------------------

    def entries_for(self, test, bless=False):
        if test.errors:
            return [Entry(test, "directives",
                          preset=failed("invalid test file: " + "; ".join(test.errors)))]
        if bless and test.kind != "golden" and not (test.kind == "exec" and test.stdout_file is not None):
            return []
        skip = self.common_skip(test)
        kind = test.kind
        if kind == "exec":
            return [Entry(test, "", self._with_skip(skip, lambda: self.run_exec(test, bless=bless)))]
        if kind == "ui":
            return [Entry(test, "", self._with_skip(skip, lambda: self.run_ui(test)))]
        if kind == "golden":
            exts = test.golden_exts
            if not exts:
                return [Entry(test, "", preset=failed(
                    "golden test has no sibling golden file (x.tokens, x.ast, ...) and no `emit:`"))]
            return [Entry(test, e, self._with_skip(skip, lambda e=e: self.run_golden(test, e, bless)))
                    for e in exts]
        if kind == "diff":
            return [Entry(test, "diff", self._with_skip(skip, lambda: self.run_diff(test)))]
        if kind == "run":
            return self.run_entries(test, skip)
        return [Entry(test, "", preset=failed("unknown test kind"))]

    def _with_skip(self, skip, fn):
        if skip:
            return static_skip(skip)
        return fn

    def run_entries(self, test, skip):
        raw_modes = test.modes or list(MODES)
        modes = [m for m in MODES if m in raw_modes]
        variants = []  # (label, mode, extra flags)
        has_opt_flag = any(f.startswith("-O") for f in test.flags)
        for m in modes:
            variants.append((m, m, []))
            if m == "native" and not has_opt_flag and "opt" in self.features:
                variants.append(("native-O1", "native", ["-O1"]))
        ctx = {"interp_obs": None}
        entries = []
        for label, mode, extra in variants:
            listed = None if skip else self.windows_only_skip("%s [%s]" % (test.id, label))
            if skip:
                run = static_skip(skip)
            elif listed:
                run = static_skip(listed)
            elif mode == "native" and test.native_after:
                run = static_skip("native after " + test.native_after)
            elif mode not in self.features:
                run = static_skip("mode unavailable: " + mode)
            elif label == "native-O1" and "native" not in self.features:
                run = static_skip("mode unavailable: native")
            elif mode == "native" and self.native_skip(test):
                run = static_skip(self.native_skip(test))
            else:
                run = (lambda m=mode, x=extra, lbl=label: self.run_program(test, m, x, lbl, ctx))
            entries.append(Entry(test, label, run))
        return entries

    # -- program execution ------------------------------------------------------------------

    def new_tmp(self):
        return Path(tempfile.mkdtemp(prefix="axtest-"))

    def compile_failure(self, test, r, what):
        """Common handling of a compiler step; returns an Outcome for an abnormal step or None."""
        if r.spawn_error:
            return failed("cannot execute %s: %s" % (what, r.spawn_error))
        if ICE_BANNER_RE.search(r.err):
            return Outcome("CRASH", "internal compiler error in %s: %s" % (what, render(r.err, 200)))
        if r.timed_out:
            return Outcome("TIMEOUT", "%s did not finish within %gs" % (what, self.step_timeout(test)))
        if is_crash_status(r.rc):
            return Outcome("CRASH", "%s died with status %s" % (what, r.rc))
        return None

    def exec_variant(self, test, mode, extra, expected_exit):
        """Compile (native) and run one variant. Returns (Outcome, None) for an abnormal result or
        (None, Observed) when the program ran."""
        timeout = self.step_timeout(test)
        flags = self.common_flags(test, extra)
        inp = self.input_arg(test)
        env = self.program_env(test)
        if mode == "interp":
            cmd = self.compiler_cmd("run", "--interp", *flags, inp)
            if test.args:
                cmd += ["--"] + test.args
            r = run_proc(cmd, timeout, self.root, stdin=test.stdin, env=env)
            bad = self.compile_failure(test, r, "`axiom0 run --interp`")
            if bad is None and r.rc == INTERP_LIMIT_EXIT and INTERP_LIMIT_CODE_PREFIX in r.err \
                    and expected_exit != INTERP_LIMIT_EXIT:
                bad = Outcome("TIMEOUT", "interpreter limit reached (exit 124): " + render(r.err, 200))
            if bad is None and is_crash_status(r.rc) and r.rc != expected_exit:
                bad = Outcome("CRASH", "interpreter run died with status %s" % r.rc)
            if bad:
                return bad, None
            return None, Observed(r.rc, r.out, r.err, cmd)
        tmp = self.new_tmp()
        try:
            linux = hostenv.is_linux_target(test.target)
            exe = tmp / ("prog" + ("" if linux else self.exe_suffix))
            bcmd = self.compiler_cmd("build", *flags, "-o", str(exe), inp)
            r = run_proc(bcmd, timeout, self.root)
            bad = self.compile_failure(test, r, "`axiom0 build`")
            if bad:
                return bad, None
            if r.rc != 0:
                return failed("build failed (exit %d): %s" % (r.rc, render(r.err, 300))), None
            if not exe.exists():
                return failed("build exited 0 but wrote no executable at the -o path"), None
            through = hostenv.linux_runner() if linux else None
            if through is not None and through.kind == "wsl":
                try:
                    cmd, _, token = through.command(exe, test.args, test.env, timeout)
                except (hostenv.NoLinuxRunner, OSError, subprocess.TimeoutExpired) as e:
                    return failed("cannot execute the built program: the Linux runner failed: %s" % e), None
                r = run_proc(cmd, timeout, self.root, stdin=test.stdin)
                if r.spawn_error is None and not r.timed_out:
                    r.rc, r.err, r.spawn_error = through.decode(token, r.rc, r.err)
            else:
                cmd = exe_cmd(exe) + test.args
                r = run_proc(cmd, timeout, self.root, stdin=test.stdin, env=env)
            if r.spawn_error:
                return failed("cannot execute the built program: " + r.spawn_error), None
            if r.timed_out:
                return Outcome("TIMEOUT", "program did not finish within %gs" % timeout), None
            if is_crash_status(r.rc) and r.rc != expected_exit:
                return Outcome("CRASH", "program died with status %s" % r.rc), None
            return None, Observed(r.rc, r.out, r.err, cmd)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def judge(self, test, obs, expected_exit):
        """Compare an Observed run with the exit/stdout/stderr expectations of the test."""
        if obs.rc != expected_exit:
            return failed("exit code %s, expected %s; stderr: %s" % (obs.rc, expected_exit, render(obs.err, 300)))
        problems = []
        if test.stdout_file is not None:
            gf = test.path.parent / test.stdout_file
            if not gf.exists():
                problems.append("stdout-file %s does not exist (run with --bless and review it)" % test.stdout_file)
            else:
                exp = gf.read_bytes()
                if exp != obs.out:
                    problems.append(byte_diff(exp, obs.out, "%s output" % test.stdout_file))
        for what, exp, act in (("stdout", test.stdout, obs.out), ("stderr", test.stderr, obs.err)):
            if exp is not None and exp != act:
                problems.append(byte_diff(exp, act, what))
        for what, needles, act in (("stdout", test.stdout_contains, obs.out),
                                   ("stderr", test.stderr_contains, obs.err)):
            for n in needles:
                if n not in act:
                    problems.append("%s does not contain %s (got %s)" % (what, render(n, 80), render(act, 120)))
        if problems:
            return failed(problems[0] if len(problems) == 1 else "%d mismatches" % len(problems),
                          "\n".join(problems))
        return passed()

    def run_program(self, test, mode, extra, label="", ctx=None):
        expected = 0 if test.exit_code is None else test.exit_code
        bad, obs = self.exec_variant(test, mode, extra, expected)
        if bad:
            return bad
        res = self.judge(test, obs, expected)
        if mode == "interp":
            is_limit = (obs.rc == INTERP_LIMIT_EXIT and INTERP_LIMIT_CODE_PREFIX in obs.err)
            if ctx is not None and not is_limit and res.state == "PASS":
                ctx["interp_obs"] = obs
            return res
        if ctx is not None and ctx.get("interp_obs") is not None:
            iobs = ctx["interp_obs"]
            if obs.rc != iobs.rc:
                return failed("interp/native disagree: interp exit %s, %s exit %s; stderr: %s"
                              % (iobs.rc, label or mode, obs.rc, render(obs.err, 300)))
            if obs.out != iobs.out:
                diff = byte_diff(iobs.out, obs.out, "stdout")
                return failed("interp/native disagree: " + diff, diff)
        return res

    def run_diff(self, test):
        variants = []  # (label, mode, extra)
        feats = self.features
        if "interp" in feats:
            variants.append(("interp", "interp", []))
        no_runner = self.native_skip(test)
        if "native" in feats and not test.native_after and not no_runner:
            variants.append(("native-O0", "native", ["-O0"]))
            if "opt" in feats:
                variants.append(("native-O1", "native", ["-O1"]))
        if len(variants) < 2:
            if no_runner:
                return skipped(no_runner)
            return skipped("fewer than two executors available (%s)" %
                           (", ".join(v[0] for v in variants) or "none"))
        expected = 0 if test.exit_code is None else test.exit_code
        observed = []
        for label, mode, extra in variants:
            bad, obs = self.exec_variant(test, mode, extra, expected)
            if bad:
                return Outcome(bad.state, "%s: %s" % (label, bad.msg))
            observed.append((label, obs))
        base_label, base = observed[0]
        for label, obs in observed[1:]:
            if obs.rc != base.rc:
                return failed("%s exit %s but %s exit %s" % (base_label, base.rc, label, obs.rc))
            if obs.out != base.out:
                return failed("stdout of %s and %s disagree" % (base_label, label),
                              byte_diff(base.out, obs.out, "stdout"))
        if test.exit_code is not None or test.stdout is not None or test.stderr is not None \
                or test.stdout_contains or test.stderr_contains:
            return self.judge(test, base, expected)
        return passed()

    # -- ui ---------------------------------------------------------------------------------

    def run_ui(self, test):
        cmd = self.compiler_cmd("check", "--json", *self.common_flags(test), self.input_arg(test))
        r = run_proc(cmd, self.step_timeout(test), self.root, env=self.program_env(test))
        bad = self.compile_failure(test, r, "`axiom0 check`")
        if bad:
            return bad
        doc = parse_diag_json(r.err)
        if doc is None:
            return failed("no schema-1 JSON diagnostics document on stderr (exit %s): %s"
                          % (r.rc, render(r.err, 200)))
        actual = []
        for d in doc.get("diagnostics", []):
            prim = d.get("primary") or {}
            actual.append((prim.get("file"), d.get("severity"), d.get("code"), prim.get("line")))
        unmatched_expected = list(test.annotations)
        unexpected = []
        for afile, sev, code, line in actual:
            found = None
            for i, (efile, esev, ecode, eline) in enumerate(unmatched_expected):
                if esev == sev and ecode == code and (eline is None or eline == line) and \
                        (efile is None or (afile and (afile.replace("\\", "/") == efile
                                                      or afile.replace("\\", "/").endswith("/" + efile)))):
                    found = i
                    break
            if found is None:
                unexpected.append("%s %s at %s" % (sev.upper() if sev else "?", code,
                                                   "line %s" % line if line else "no position"))
            else:
                del unmatched_expected[found]
        missing = ["%s %s at %s" % (sev.upper(), code, "line %s" % line if line else "any position")
                   for (_f, sev, code, line) in unmatched_expected]
        problems = []
        if missing:
            problems.append("missing diagnostics: " + "; ".join(missing))
        if unexpected:
            problems.append("unexpected diagnostics: " + "; ".join(unexpected))
        errors = sum(1 for a in actual if a[1] == "error")
        want_rc = 1 if errors else 0
        if r.rc != want_rc:
            problems.append("exit code %s, expected %s for %d error(s)" % (r.rc, want_rc, errors))
        if problems:
            return failed(" | ".join(problems))
        return passed()

    # -- golden -----------------------------------------------------------------------------

    def run_golden(self, test, ext, bless):
        cmd = self.compiler_cmd("inspect", "--emit=" + ext, *self.common_flags(test), self.input_arg(test))
        r = run_proc(cmd, self.step_timeout(test), self.root, env=self.program_env(test))
        bad = self.compile_failure(test, r, "`axiom0 inspect --emit=%s`" % ext)
        if bad:
            return bad
        expected_exit = 0 if test.exit_code is None else test.exit_code
        if r.rc != expected_exit:
            return failed("inspect exit code %s, expected %s; stderr: %s" % (r.rc, expected_exit, render(r.err, 300)))
        golden = test.path.with_name(test.path.stem + "." + ext)
        if bless:
            old = golden.read_bytes() if golden.exists() else None
            if old == r.out:
                return passed("unchanged")
            golden.write_bytes(r.out)
            return passed("blessed (%s)" % ("new file" if old is None else "updated"))
        if not golden.exists():
            return failed("golden file %s does not exist (run with --bless and review it)" % golden.name)
        exp = golden.read_bytes()
        if exp != r.out:
            return failed(byte_diff(exp, r.out, "%s output" % golden.name),
                          byte_diff(exp, r.out, "%s output" % golden.name))
        return passed()

    # -- exec manifests ---------------------------------------------------------------------

    def run_exec(self, test, bless=False):
        tmp = self.new_tmp()
        try:
            subst = {
                "compiler": self.compiler.as_posix(),
                "build": self.build_dir.as_posix(),
                "root": self.root.as_posix(),
                "test_dir": test.path.parent.as_posix(),
                "tmp": tmp.as_posix(),
                "std_root": (self.root / "std").as_posix(),
            }
            try:
                raw_tokens = shlex.split(test.cmd)
            except ValueError as e:
                return failed("cannot split cmd: %s" % e)
            # placeholders are substituted per token after splitting, so paths with spaces stay whole
            tokens = []
            for tok in raw_tokens:
                for k, v in subst.items():
                    tok = tok.replace("{" + k + "}", v)
                m = re.search(r"\{[a-z_]+\}", tok)
                if m:
                    return failed("unknown placeholder %s in cmd (known: %s)" % (m.group(0), ", ".join(sorted(subst))))
                tokens.append(tok)
            tokens = resolve_exec_tokens(tokens, self.root) + test.args
            r = run_proc(tokens, self.step_timeout(test), self.root, stdin=test.stdin,
                         env=hostenv.python_path_env(self.program_env(test)))
            if r.spawn_error:
                return failed("cannot execute `%s`: %s" % (tokens[0] if tokens else "", r.spawn_error))
            if r.timed_out:
                return Outcome("TIMEOUT", "command did not finish within %gs" % self.step_timeout(test))
            expected = 0 if test.exit_code is None else test.exit_code
            if is_crash_status(r.rc) and r.rc != expected:
                return Outcome("CRASH", "command died with status %s" % r.rc)
            reason = hostenv.skip_reason(r.rc, r.out) if r.rc != expected else None
            if reason is not None:
                return skipped(reason)
            if bless and test.stdout_file is not None:
                if r.rc != expected:
                    return failed("exit code %s, expected %s; stderr: %s" % (r.rc, expected, render(r.err, 300)))
                gf = test.path.parent / test.stdout_file
                old = gf.read_bytes() if gf.exists() else None
                if old == r.out:
                    return passed("unchanged")
                gf.write_bytes(r.out)
                return passed("blessed (%s)" % ("new file" if old is None else "updated"))
            return self.judge(test, Observed(r.rc, r.out, r.err, tokens), expected)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def parse_diag_json(err):
    """The schema-1 diagnostics document (AXD-063): the last stderr line that is a JSON object."""
    for line in reversed(err.split(b"\n")):
        line = line.strip()
        if not line.startswith(b"{"):
            continue
        try:
            doc = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(doc, dict) and isinstance(doc.get("diagnostics"), list):
            return doc
    return None


def apply_xfail(test, out):
    if test.xfail is None:
        return out
    task, reason = test.xfail
    if out.state == "PASS":
        return Outcome("XPASS", "expected failure (%s: %s) passed; remove the `xfail:` directive" % (task, reason))
    if out.state == "FAIL":
        return Outcome("XFAIL", "%s: %s -- %s" % (task, reason, out.msg.splitlines()[0] if out.msg else ""), out.detail)
    return out


TAIL_LINES = 30
TAIL_BYTES = 4096


def failure_tail(err, out, max_lines=TAIL_LINES, max_bytes=TAIL_BYTES):
    """The last `max_lines` lines (at most `max_bytes` bytes) of a process's stderr followed by its stdout
    (T449d). A stdout part is introduced by a `--- stdout ---` line when both streams carry text."""
    nl = "\n"
    e = err.decode("utf-8", "replace").replace("\r\n", nl).rstrip(nl)
    o = out.decode("utf-8", "replace").replace("\r\n", nl).rstrip(nl)
    text = e if not o else (o if not e else e + nl + "--- stdout ---" + nl + o)
    lines = text.split(nl) if text else []
    text = nl.join(lines[-max_lines:])
    raw = text.encode("utf-8")
    if len(raw) > max_bytes:
        text = raw[-max_bytes:].decode("utf-8", "ignore")
    return text


def attach_failure_info(out):
    """Record exit status and output tail of the entry's last process on a failing outcome (T449d)."""
    proc = getattr(_TLS, "last_proc", None)
    _TLS.last_proc = None
    if out.state in FAIL_STATES and out.tail is None and proc is not None:
        out.rc = proc.rc
        out.tail = failure_tail(proc.err, proc.out)


def execute_entry(entry):
    t0 = time.time()
    _TLS.last_proc = None
    _TLS.peak_bytes = 0
    if entry.preset is not None:
        out = entry.preset
    else:
        try:
            out = apply_xfail(entry.test, entry.run())
        except Exception as e:  # a bug in the runner must not look like a pass
            out = failed("runner error: %s: %s" % (type(e).__name__, e))
        attach_failure_info(out)
        out.peak = _TLS.peak_bytes
    return entry, out, int((time.time() - t0) * 1000)


def execute_group(group):
    return [execute_entry(e) for e in group]


# ----------------------------------------------------------------------------------------------
# Memory-aware parallelism (T780, ADR-0064 D6, REQ-OWNER-012)
#
# One selfhost test or self-build stage peaks around 5 GB, so `-j` cannot be a function of the CPU count alone:
#   default -j = max(1, min(cpus, 8, floor(0.7 x available RAM at start / 1 GB)))        (`default_jobs`)
#   a test may start only when  sum(reserved peaks of the running tests) + its own  <=  0.8 x available RAM at start
#   (`MemScheduler`); a test whose reserve alone exceeds the budget runs alone. The reserve of an id is its recorded
#   peak RSS (`peak_mb` in durations.json, measured as max(PeakWorkingSetSize, PeakPagefileUsage) of the heaviest
#   process of the test), 1 GB when unknown, and 0 for a result served from the cache.
# An explicit `-j N` stays an upper bound on the number of tests in flight, not a promise: the memory budget applies
# on top of it. Tests start strictly in the planned (longest-first) order, so a heavy test is never starved by a
# stream of small ones. Free RAM is read through `bootstrap.available_physical_bytes()` (override:
# `AXIOM_AVAILABLE_RAM_MB`; unknown host: no memory limit, `-j` falls back to min(cpus, 8)).
# ----------------------------------------------------------------------------------------------

GIB = 1 << 30
MIB = 1 << 20
JOBS_CAP = 8                     # historical ceiling of the default
UNKNOWN_PEAK_BYTES = 1 * GIB     # reserve of a test without a recorded peak


def default_jobs(avail_bytes, cpus):
    """min(cpus, 8, floor(0.7 x avail / 1 GB)), at least 1; no memory term when the free RAM is unknown (None)."""
    j = min(max(1, int(cpus or 1)), JOBS_CAP)
    if avail_bytes is not None:
        j = min(j, (int(avail_bytes) * 7) // (10 * GIB))
    return max(1, j)


def memory_budget(avail_bytes):
    """0.8 x the available physical RAM at start; None (no limit) when it is unknown."""
    return None if avail_bytes is None else (int(avail_bytes) * 8) // 10


class MemScheduler:
    """Runs `fn(item)` for the items in order on up to `jobs` threads under a memory budget.

    `need_of(item)` is the reserve in bytes. An item starts when every earlier item has started AND
    (nothing is running OR running_bytes + need <= budget): the sum of the reserves of concurrently running items
    never exceeds the budget unless a single item is larger than the budget, which then runs alone. `budget` None
    means no memory limit (only `jobs` bounds the concurrency). Results come back in item order; the first
    exception raised by `fn` is re-raised after all running items finished (later items are not started)."""

    def __init__(self, budget_bytes, jobs):
        self.budget = budget_bytes
        self.jobs = max(1, int(jobs))
        self.cond = threading.Condition()
        self.max_bytes = 0          # observed high-water mark of the summed reserves
        self.max_running = 0
        self.oversize_alone = 0     # items larger than the budget (each ran alone)

    def run(self, items, fn, need_of):
        items = list(items)
        n = len(items)
        needs = [max(0, int(need_of(it))) for it in items]
        results = [None] * n
        st = {"next": 0, "turn": 0, "running": 0, "bytes": 0, "error": None}
        cond = self.cond

        def worker():
            while True:
                with cond:
                    if st["error"] is not None or st["next"] >= n:
                        return
                    i = st["next"]
                    st["next"] += 1
                    need = needs[i]
                    while True:
                        if st["error"] is not None:
                            cond.notify_all()
                            return
                        fits = self.budget is None or st["running"] == 0 or st["bytes"] + need <= self.budget
                        if st["turn"] == i and fits:
                            break
                        cond.wait()
                    st["turn"] = i + 1
                    st["running"] += 1
                    st["bytes"] += need
                    self.max_bytes = max(self.max_bytes, st["bytes"])
                    self.max_running = max(self.max_running, st["running"])
                    if self.budget is not None and need > self.budget:
                        self.oversize_alone += 1
                    cond.notify_all()
                try:
                    results[i] = fn(items[i])
                except BaseException as e:   # noqa: BLE001 - re-raised below
                    with cond:
                        if st["error"] is None:
                            st["error"] = e
                finally:
                    with cond:
                        st["running"] -= 1
                        st["bytes"] -= need
                        cond.notify_all()

        threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(self.jobs, max(1, n)))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if st["error"] is not None:
            raise st["error"]
        return results


def mem_line(jobs, explicit, avail, cpus, budget):
    """The one line `axtest.py` prints before it runs tests."""
    if avail is None:
        return "axtest: -j %d (%s; cpus %d; available RAM unknown: no memory budget)" % (
            jobs, "explicit upper bound" if explicit else "default", cpus)
    return ("axtest: -j %d (%s; cpus %d, available RAM %.1f GB at start) memory budget %.1f GB "
            "(0.8 x available; unknown peak = 1 GB)" % (
                jobs, "explicit upper bound" if explicit else "default min(cpus, 8, 0.7 x RAM / 1 GB)",
                cpus, avail / GIB, budget / GIB))


class Progress:
    """`--progress` (T473e): one stderr line per completed test id, `[k/N] STATE id (secs)`, in completion order,
    plus a heartbeat `still running: <ids in flight>` after `heartbeat_s` seconds without a completion.
    Never touches stdout. Thread-safe: `begin`/`done` are called from the worker threads."""

    def __init__(self, total, heartbeat_s=300.0, stream=None):
        self.total = total
        self.heartbeat_s = heartbeat_s
        self.stream = stream if stream is not None else sys.stderr
        self.k = 0
        self.inflight = {}
        self.lock = threading.Lock()
        self.last = time.time()
        self.stop_ev = threading.Event()
        self.thread = None

    def _write(self, text):
        try:
            self.stream.write(text + "\n")
            self.stream.flush()
        except Exception:
            pass

    @staticmethod
    def state_of(group_results):
        states = [o.state for _e, o, _ms in group_results]
        for s in ("CRASH", "TIMEOUT", "XPASS", "FAIL"):
            if s in states:
                return s
        if "XFAIL" in states:
            return "XFAIL"
        if states and all(s == "SKIP" for s in states):
            return "SKIP"
        return "PASS"

    def begin(self, test_id):
        with self.lock:
            self.inflight[test_id] = time.time()

    def done(self, test_id, group_results, note=""):
        secs = sum(ms for _e, _o, ms in group_results) / 1000.0
        with self.lock:
            self.inflight.pop(test_id, None)
            self.k += 1
            self.last = time.time()
            self._write("[%d/%d] %s %s (%.1fs)%s" % (self.k, self.total, self.state_of(group_results), test_id, secs,
                                                      (" " + note) if note else ""))

    def start(self):
        if self.heartbeat_s and self.heartbeat_s > 0:
            self.thread = threading.Thread(target=self._beat, daemon=True)
            self.thread.start()

    def _beat(self):
        step = min(1.0, max(0.05, self.heartbeat_s / 4.0))
        while not self.stop_ev.wait(step):
            with self.lock:
                if time.time() - self.last < self.heartbeat_s or not self.inflight:
                    continue
                ids = sorted(self.inflight, key=lambda i: self.inflight[i])
                shown = ids[:10] + (["... +%d more" % (len(ids) - 10)] if len(ids) > 10 else [])
                self.last = time.time()
                self._write("still running: %s" % " ".join(shown))

    def stop(self):
        self.stop_ev.set()


def is_weak_native_evidence(entry, out):
    t = entry.test
    if t.kind != "run" or entry.label not in ("native", "native-O1"):
        return False
    if out.state == "SKIP":
        return False
    if t.exit_code is not None and t.exit_code != 0:
        return False
    if (t.stdout is not None or t.stderr is not None or t.stdout_contains
            or t.stderr_contains or t.stdout_file is not None):
        return False
    return True


# ----------------------------------------------------------------------------------------------
# Reporting
# ----------------------------------------------------------------------------------------------

def count(results):
    c = {s: 0 for s in STATES}
    for _e, out, _ms in results:
        c[out.state] += 1
    fail = c["FAIL"] + c["XPASS"] + c["CRASH"] + c["TIMEOUT"]
    total = len(results)
    return c, fail, total


def total_line(results):
    c, fail, total = count(results)
    return "TOTAL %d PASS %d FAIL %d SKIP %d XFAIL %d" % (total, c["PASS"], fail, c["SKIP"], c["XFAIL"])


def build_parser():
    ap = argparse.ArgumentParser(
        prog="axtest.py",
        description="Axiom test runner. Discovers tests/**.ax, tests/**.test and project directories.")
    ap.add_argument("filters", nargs="*", metavar="FILTER",
                    help="run only tests whose id contains any FILTER (same as --filter)")
    ap.add_argument("--filter", action="append", default=[], metavar="TEXT",
                    help="run only tests whose id (path under tests/) contains TEXT; repeatable")
    ap.add_argument("--compiler", default=os.environ.get("AXIOM0") or hostenv.default_compiler_arg("axiom0"),
                    help="compiler under test (default $AXIOM0, else build/axiom0.exe on Windows and build/axiomc2 "
                         "elsewhere; a .py file is run with python)")
    ap.add_argument("--build-dir", default=None, help="the {build} placeholder of exec manifests "
                    "(default: the directory of --compiler)")
    ap.add_argument("--std-root", default=None, help="passed to the compiler as --std-root "
                    "(default: `std` when the directory exists)")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="repository root; tests are read from <root>/tests (default: parent of tools/)")
    ap.add_argument("-j", "--jobs", type=int, default=None, metavar="N",
                    help="upper bound of tests in flight (default min(cpus, 8, floor(0.7 x available RAM / 1 GB)), "
                         "at least 1; T780). A memory-token scheduler additionally keeps the summed recorded peaks "
                         "of the running tests below 0.8 x the RAM available at start; the longest known tests "
                         "start first")
    ap.add_argument("--timeout-scale", type=float, default=1.0, metavar="N",
                    help="multiply every step timeout by N (default 1)")
    ap.add_argument("--exclude-requires", action="append", default=[], metavar="NAME",
                    help="SKIP tests with `requires: NAME` (e.g. axiom0-internal when testing axiomc)")
    ap.add_argument("--verbose", "-v", action="store_true", help="print every result and failure details")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable results as one JSON document on stdout "
                         "(the TOTAL line and the selection/cache/baseline lines go to stderr)")
    ap.add_argument("--bless", action="store_true",
                    help="rewrite the golden files of the selected golden tests (review the diff!); "
                         "never uses the result cache")
    ap.add_argument("--list", action="store_true", help="list the selected test ids and exit")
    ap.add_argument("--list-directive", metavar="NAME[:VALUE]",
                    help="list files that carry the directive (e.g. native-after:T033) and exit")
    ap.add_argument("--windows-only-list", metavar="PATH", default=None,
                    help="SKIP the tests listed in PATH as windows-only (default: tests/windows-only.list on hosts "
                         "other than Windows, nothing on Windows)")
    ap.add_argument("--exe-suffix", default=hostenv.EXE_SUFFIX,
                    help=argparse.SUPPRESS)  # self-test hook: stub compilers write .py "executables"
    ap.add_argument("--progress", action="store_true",
                    help="stream one stderr line per completed test id, `[k/N] STATE id (secs)`, and a "
                         "`still running: <ids>` heartbeat after 300 s without a completion (stdout unchanged)")
    ap.add_argument("--heartbeat-s", type=float, default=300.0, metavar="S",
                    help=argparse.SUPPRESS)  # self-test hook: heartbeat interval of --progress
    # -- T437a: result cache (ADR-0041 section 4) -------------------------------------------------
    g = ap.add_argument_group("result cache (ADR-0041 S1-S8)")
    g.add_argument("--cache-dir", default=None, metavar="DIR",
                   help="cache directory (default <main checkout>/_workspaces/artifacts/axtest-cache; a snapshot "
                        "shares the main checkout's cache)")
    g.add_argument("--no-cache", action="store_true",
                   help="never report a cached result (every selected test runs); fresh PASS results are still "
                        "recorded")
    g.add_argument("--gate", action="store_true",
                   help="QA gate mode (S5): use only entries produced inside a build-snap-* snapshot whose base "
                        "commit is an ancestor of HEAD; implies --verify-sample")
    g.add_argument("--verify-sample", nargs="?", const=-1, type=int, default=None, metavar="SEED",
                   help="re-run max(20, 5%%) of the cache hits fresh (S6); seed printed; a mismatch disables "
                        "the cache for the run")
    g.add_argument("--cache-max-mb", type=int, default=1024, metavar="MB",
                   help="LRU bound of the cache entries (default 1024)")
    # -- T437a: selection -----------------------------------------------------------------------
    s = ap.add_argument_group("selection (T437a)")
    s.add_argument("--id-file", metavar="PATH",
                   help="run exactly the test ids listed in PATH (one per line, `#` comments)")
    s.add_argument("--affected", nargs="+", metavar="CHANGE",
                   help="select the tests affected by a change set: a git range `A..B`, `@file` (one changed "
                        "path per line) or paths; prints the derivation of every id")
    s.add_argument("--smoke", action="store_true",
                   help="select the smoke set of tests/smoke.list (always: ids + one id per group pool)")
    s.add_argument("--seed", type=int, default=None, metavar="N",
                   help="seed of the smoke draw (default: derived from the change set)")
    s.add_argument("--check", action="store_true",
                   help="with --smoke: validate tests/smoke.list and its duration bound, then exit")
    s.add_argument("--baseline", metavar="FILE",
                   help="after the run print BASELINE OK or NEW FAILURES: <ids> (+ BASELINE NOW PASSING: "
                        "<ids>); the exit status is unchanged")
    return ap


def select(tests, filters):
    if not filters:
        return tests
    # `tests/run/numeric` (a path from the repository root) selects the same ids as `run/numeric`
    filters = [f.replace("\\", "/")[len("tests/"):] if f.replace("\\", "/").startswith("tests/") else f
               for f in filters]
    return [t for t in tests if any(f in t.id for f in filters)]


def read_id_file(path):
    ids = []
    with open(path, "rb") as f:
        for line in f.read().decode("utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                ids.append(line.split()[0])
    return ids


def read_baseline(path):
    """First column of every non-comment line (ADR-0041 section 1)."""
    return set(read_id_file(path))


FAIL_STATES = ("FAIL", "XPASS", "CRASH", "TIMEOUT")


def baseline_report(results, baseline):
    """(new failing ids, baseline ids now passing) by test id (all modes of an id share its line)."""
    failing = set()
    ran = {}
    for e, o, _ms in results:
        tid = e.test.id
        st = ran.setdefault(tid, set())
        st.add(o.state)
        if o.state in FAIL_STATES:
            failing.add(tid)
    new = sorted(failing - baseline)
    now_passing = sorted(t for t in baseline if t in ran and t not in failing and "PASS" in ran[t])
    return new, now_passing


# ----------------------------------------------------------------------------------------------
# Cache plumbing (T437a)
# ----------------------------------------------------------------------------------------------

class Plan:
    """How one test group (all entries of one test) is executed: cached, fresh, or fresh for the sample."""

    def __init__(self, grp):
        self.grp = grp
        self.test = grp[0].test
        self.real = [e for e in grp if e.preset is None and not e.static_skip]
        self.cacheable = False
        self.reason = None
        self.pre = None
        self.prekey = None
        self.deps_before = None
        self.rec = None          # a valid cache record (hit)
        self.verify = False      # hit chosen for the verification sample: run fresh
        self.estimate = 0
        self.need = 0            # T780: bytes reserved by the memory scheduler
        self.need_src = "unknown"
        self.source = None       # dep_source: exact | superset
        self.guard_before = None


def dkey(label):
    """Key of a mode in durations.json (the empty label of ui/golden-less/exec entries is `-`)."""
    return label or "-"


def runner_module_files():
    here = Path(__file__).resolve().parent
    return sorted(str(p) for p in list(here.glob("axtest*.py")) + list(here.glob("hostenv.py")))


class CacheGlue:
    """Builds key material for the runner's tests and runs/stores the groups."""

    def __init__(self, runner, cache, dep_mode):
        self.runner = runner
        self.cache = cache
        self.dep_mode = dep_mode
        self.std_dir = None
        if runner.std_root_args:
            sp = Path(runner.std_root_args[1])
            self.std_dir = sp if sp.is_absolute() else runner.root / sp
        self.std_index = axtest_cache.StdIndex(self.std_dir)
        self.std_rel = cache.rel(self.std_dir) if self.std_dir else None

    # -- S4 ----------------------------------------------------------------------------------
    def uncacheable_reason(self, test, real):
        if not real:
            return "nothing to run"
        if test.errors:
            return "invalid test"
        if test.nocache:
            return "nocache:"
        if test.requires or test.skip_unless:
            return "requires/skip-unless host feature"
        if test.xfail is not None:
            return "xfail"
        if hostenv.is_linux_target(test.target) and test.kind in ("run", "diff"):
            return "Linux target (the runner is outside the cache key)"
        if test.kind == "exec" and not test.cache_inputs:
            return "cmd: test without cache-inputs:"
        # conservative in both dependency modes: the test's own sources and the std modules they reach
        texts = []
        for f in self.source_files(test):
            try:
                texts.append(Path(f).read_bytes().decode("utf-8", "replace"))
            except OSError:
                pass
        r = self.std_index.nondet_reason(texts)
        if r:
            return "nondeterministic (%s)" % r
        return None

    def source_files(self, test):
        p = Path(test.path)
        files = []
        if p.is_dir():
            files.extend(sorted(p.rglob("*.ax")))
        else:
            files.append(p)
        inp = Path(test.input)
        if inp != p:
            if inp.is_dir():
                files.extend(sorted(inp.rglob("*.ax")))
            elif inp.is_file():
                files.append(inp)
        return files

    def test_dir(self, test):
        p = Path(test.path)
        return p if p.is_dir() else p.parent

    # -- S1 ----------------------------------------------------------------------------------
    def pre_material(self, test, labels, dep_source):
        r = self.runner
        c = self.cache
        p = Path(test.path)
        if p.is_dir():
            test_bytes = "tree:" + c.hasher.tree(p)
        else:
            test_bytes = c.hasher.file(p) or "missing"
        expect = {}
        if test.kind == "golden":
            for ext in test.golden_exts:
                g = p.with_name(p.stem + "." + ext)
                expect[c.rel(g)] = c.hasher.file(g) or "absent"
        if test.stdout_file is not None:
            g = p.parent / test.stdout_file
            expect[c.rel(g)] = c.hasher.file(g) or "absent"
        env = {}
        penv = r.program_env(test)
        for k in sorted(penv):
            if k == "AXIOM_STD" or k.startswith("AXIOM") or k.startswith("AX_"):
                env[k] = penv[k]
        return {
            "schema": axtest_cache.SCHEMA,
            "compiler": c.compiler_sha,
            "runner": c.runner_sha,
            "test": test.id,
            "kind": test.kind,
            "labels": labels,
            "features": sorted(r.features),
            "options": {"std_root_args": list(r.std_root_args), "timeout_scale": r.timeout_scale,
                        "exe_suffix": r.exe_suffix, "exclude_requires": sorted(r.exclude_requires)},
            "env": env,
            "argv": {"input": r.input_arg(test), "flags": r.common_flags(test), "args": list(test.args),
                     "cmd": test.cmd},
            "test_bytes": test_bytes,
            "expect": expect,
            "platform": c.platform,
            "dep_source": dep_source,
        }

    def superset_deps(self, test, with_std=True):
        c = self.cache
        tdir = self.test_dir(test)
        deps = [["tree", c.rel(tdir)]]
        inp = Path(test.input)
        try:
            inp.resolve().relative_to(tdir.resolve())
        except ValueError:
            deps.append(["tree", c.rel(inp if inp.is_dir() else inp.parent)])
        if with_std and self.std_dir is not None:
            deps.append(["tree", c.rel(self.std_dir)])
        for ci in test.cache_inputs:
            q = c.abs(ci)
            deps.append(["tree" if q.is_dir() else "file?", c.rel(q)])
        deps.extend(c.ancestor_toml_deps(tdir if not Path(test.path).is_dir() else tdir.parent))
        return deps

    def guard_deps(self, test):
        """Inputs of an exact-mode entry besides the compiler-reported list: what the program may read at run
        time. T437b round 1 (QA F1): the same conservative rule as the superset mode minus the std root -- the
        contents of the test's directory tree (ADR-0041 S4 addendum: a test may read files of its own directory
        without declaring them), the input's directory when it lies elsewhere, every `cache-inputs:` path and the
        ancestor `axiom.toml` probes -- plus the test directory listing."""
        c = self.cache
        tdir = self.test_dir(test)
        deps = [["dirlist", c.rel(tdir)]]
        deps.extend(self.superset_deps(test, with_std=False))
        return deps

    def prepare(self, plan):
        test = plan.test
        reason = self.uncacheable_reason(test, plan.real)
        if reason:
            plan.reason = reason
            return
        exact = self.dep_mode == "exact" and test.kind != "exec"
        source = "exact" if exact else "superset"
        labels = [e.label for e in plan.real]
        plan.pre = self.pre_material(test, labels, source)
        plan.prekey = axtest_cache.sha256_bytes(axtest_cache.canonical(plan.pre).encode("utf-8"))
        plan.cacheable = True
        plan.source = source
        if not exact:
            plan.deps_before = self.cache.with_digests(self.superset_deps(test), memo=True)
        else:
            plan.guard_before = self.cache.with_digests(self.guard_deps(test), memo=True)
        plan.rec = self.cache.lookup(plan.prekey, plan.pre)

    def run_fresh(self, plan, store=True):
        """Execute the group; store a PASS record when allowed (S2/S3)."""
        c = self.cache
        use_sink = store and plan.cacheable and c.write and plan.source == "exact"
        sink = None
        if use_sink:
            sink = {"dir": tempfile.mkdtemp(prefix="axtest-deps-"), "files": []}
            _TLS.dep_sink = sink
        try:
            res = [execute_entry(e) for e in plan.grp]
        finally:
            _TLS.dep_sink = None
        try:
            if store and plan.cacheable and c.write:
                self._store(plan, res, sink)
        except Exception as e:   # a cache problem must never change a result
            c.skip_store("store error: %s" % type(e).__name__)
        finally:
            if sink is not None:
                shutil.rmtree(sink["dir"], ignore_errors=True)
        return res

    def _store(self, plan, res, sink):
        c = self.cache
        results = {}
        for e, o, ms in res:
            if e in plan.real:
                if o.state != "PASS":
                    c.skip_store("not PASS")
                    return
                results[e.label] = {"state": "PASS", "ms": ms, "msg": o.msg}
        test = plan.test
        labels = [e.label for e in plan.real]
        pre_after = self.pre_material(test, labels, plan.source)
        if pre_after != plan.pre:
            c.skip_store("inputs changed during the run")
            return
        if plan.source == "superset":
            after = c.with_digests(self.superset_deps(test))
            c.store(test.id, plan.prekey, plan.pre, plan.deps_before, after, results, "superset")
            return
        # exact: every compiler invocation must have written its dependency list
        reported = {}
        if not sink["files"]:
            c.skip_store("no compiler invocation")
            return
        for f in sink["files"]:
            lst = axtest_cache.parse_dep_file(f)
            if lst is None:
                c.skip_store("compiler wrote no dependency file")
                return
            for path, sha in lst:
                rel = c.rel(c.abs(path))
                if reported.get(rel, sha) != sha:
                    c.skip_store("inconsistent dependency hashes")
                    return
                reported[rel] = sha
        nd = axtest_cache.exact_deps_nondet(sorted(reported), self.std_rel, self.std_index, c.root)
        if nd:
            c.skip_store("nondeterministic (%s)" % nd)
            return
        guard_after = c.with_digests(self.guard_deps(test))
        if guard_after != plan.guard_before:
            c.skip_store("inputs changed during the run")
            return
        before = [["file", r, s] for r, s in sorted(reported.items())]
        dirs = sorted({posixpath_parent(r) for r in reported})
        kinds = [["file", r] for r in sorted(reported)] + [["dirlist", d] for d in dirs] + \
            [[k, r] for k, r, _d in guard_after]
        after_all = c.with_digests(kinds)
        after_files = [x for x in after_all if x[0] == "file"]
        if after_files != before:
            c.skip_store("dependency changed during the run")
            return
        c.store(test.id, plan.prekey, plan.pre, after_all, after_all, results, "exact",
                exact_paths=sorted(reported))


def posixpath_parent(rel):
    i = rel.rfind("/")
    return rel[:i] if i > 0 else "."


def hit_results(plan):
    out = []
    for e in plan.grp:
        if e in plan.real:
            e.cached = True
            ms = 0
            msg = ""
            try:
                r = plan.rec["results"][e.label]
                ms = int(r.get("ms", 0))
                msg = str(r.get("msg", ""))
            except (KeyError, TypeError, ValueError, AttributeError):
                ms = 0
            out.append((e, passed(msg), ms))   # same message as the run that produced the entry
        else:
            out.append(execute_entry(e))
    return out


def reserve_bytes(plan, peaks_mb, fresh=False):
    """(bytes, source) the scheduler reserves for a plan: 0 for a result served from the cache, else the recorded
    peak of the id, else 1 GB (`UNKNOWN_PEAK_BYTES`)."""
    if plan.rec is not None and not plan.verify and not fresh:
        return 0, "cached"
    mb = peaks_mb.get(plan.test.id)
    if mb:
        return int(float(mb) * MIB), "recorded"
    return UNKNOWN_PEAK_BYTES, "unknown"


def estimate_ms(test, entries, durations):
    known = durations.get(test.id) or {}
    total = 0
    for e in entries:
        if dkey(e.label) in known:
            total += int(known[dkey(e.label)])
        elif e.preset is not None or e.static_skip:
            continue
        else:
            # unknown: half of the declared step timeout, else 0.5 s
            total += int((test.timeout or 1.0) * 500)
    return total


def change_seed(root, changed=None):
    """Default smoke seed: hash of the change set (each gate draws differently within a group)."""
    if changed is not None:
        data = "\n".join(sorted(changed)).encode("utf-8")
        h = axtest_cache.sha256_bytes(data)
    else:
        h = axtest_cache.changeset_digest(root) or ("0" * 64)
    return int(h[:8], 16)


def _ensure_selfhost_bundles(root, opts, info):
    """Ensure generated selfhost/std bundles are up to date before test discovery."""
    try:
        import gen_selfhost_bundles as gsb  # noqa: E402
    except ImportError:
        return
    if not gsb.generators(root):
        return
    filters = list(opts.filters or []) + list(opts.filter or [])
    if filters and not (opts.smoke or opts.affected or opts.id_file or opts.list_directive):
        mids = [p[len("tests/"):] if p.startswith("tests/") else p for p in gsb.manifest_entries_of(root)]
        if mids and not any(
            any(f in mid for mid in mids) or f in "selfhost/bundles_current.test"
            for f in filters
        ):
            return
    r = gsb.ensure_bundles(root)
    if not r.skipped:
        info(r.summary("regen"))
    if not r.ok:
        print(r.failure_text(), file=sys.stderr)
        sys.exit(1)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass
    ap = build_parser()
    opts = ap.parse_args(argv)
    if (opts.jobs is not None and opts.jobs < 1) or opts.timeout_scale <= 0:
        ap.error("-j must be >= 1 and --timeout-scale > 0")
    if opts.check and not opts.smoke:
        ap.error("--check needs --smoke")
    if opts.cache_dir is not None and not opts.cache_dir.strip():
        ap.error("--cache-dir is empty")
    root = Path(native_path(opts.root)).resolve()
    info_stream = sys.stderr if opts.json else sys.stdout

    def info(text):
        print(text, file=info_stream)

    cache_dir = Path(native_path(opts.cache_dir)).resolve() if opts.cache_dir else \
        axtest_cache.default_cache_dir(root)
    durations = axtest_cache.load_durations(cache_dir)
    peaks_mb = axtest_cache.load_peaks(cache_dir)
    _ensure_selfhost_bundles(root, opts, info)
    all_tests = discover(root / "tests")

    import axtest_affected  # noqa: E402  (selection: --affected, --smoke)

    if opts.smoke and opts.check:
        return axtest_affected.smoke_check_main(root, all_tests, durations, info)

    tests = all_tests
    selected = None          # set of ids, or None for "everything"
    doc_extra = {}
    if opts.id_file:
        selected = set(read_id_file(native_path(opts.id_file)))
        unknown = sorted(selected - {t.id for t in all_tests})
        for u in unknown:
            info("UNKNOWN-ID %s" % u)
    changed_for_seed = None
    if opts.affected:
        try:
            aff = axtest_affected.derive(root, opts.affected, all_tests, cache_dir)
        except axtest_affected.AffectedError as e:
            print("axtest: --affected: %s" % e, file=sys.stderr)
            return 2
        for line in aff.lines():
            info(line)
        changed_for_seed = aff.changed
        selected = (selected or set()) | set(aff.ids)
        doc_extra["affected"] = aff.as_dict()
    if opts.smoke:
        seed = opts.seed if opts.seed is not None else change_seed(root, changed_for_seed)
        try:
            sm = axtest_affected.smoke_select(root, all_tests, seed)
        except axtest_affected.AffectedError as e:
            print("axtest: --smoke: %s" % e, file=sys.stderr)
            return 2
        for line in sm.lines():
            info(line)
        selected = (selected or set()) | set(sm.ids)
        doc_extra["smoke"] = sm.as_dict()
    if selected is not None:
        tests = [t for t in tests if t.id in selected]
    tests = select(tests, opts.filters + opts.filter)
    if opts.id_file and not tests:
        narrowed = " with the FILTER(s) given" if opts.filters or opts.filter else ""
        print("axtest: --id-file %s selects no test%s: no listed id names a test under %s that the selection "
              "keeps; nothing was run" % (opts.id_file, narrowed, root / "tests"), file=sys.stderr)
        return 2

    if opts.list_directive:
        name, _, value = opts.list_directive.partition(":")
        hits = sorted(t.id for t in tests if t.has_directive(name, value.strip() or None))
        for h in hits:
            print(h)
        return 0

    try:
        runner = Runner(opts)
    except (OSError, ValueError) as e:
        print("axtest: %s" % e, file=sys.stderr)
        return 2
    entry_groups = []
    for t in tests:
        grp = runner.entries_for(t, bless=opts.bless)
        if grp:
            entry_groups.append(grp)
    if opts.list:
        for grp in entry_groups:
            for e in grp:
                print(e.name)
        return 0

    # Tests run with cwd=root and several use build/ as their scratch directory (async-io file
    # fixtures). A snapshot or fresh checkout has no build/ until a compiler build creates it,
    # so the runner guarantees it instead of failing those tests on a missing directory (T651s).
    (root / "build").mkdir(exist_ok=True)

    # -- result cache ----------------------------------------------------------------------
    plans = [Plan(g) for g in entry_groups]
    cache = None
    glue = None
    if not opts.bless:
        _ = runner.features            # probe outside the worker threads
        cache = axtest_cache.Cache(cache_dir, root, runner.compiler, runner_module_files(),
                                   read=not opts.no_cache, write=True, gate=opts.gate,
                                   max_bytes=max(1, opts.cache_max_mb) << 20)
        dep_mode = cache.dep_mode(runner.compiler_cmd, runner.std_root_args)
        glue = CacheGlue(runner, cache, dep_mode)
        for p in plans:
            try:
                glue.prepare(p)
            except Exception as e:   # never let a cache problem hide a test: run it fresh
                p.cacheable = False
                p.rec = None
                p.reason = "cache error: %s" % type(e).__name__
    hits = [p for p in plans if p.rec is not None]
    sample_seed = None
    if cache is not None and hits and (opts.gate or opts.verify_sample is not None):
        import math
        import random
        sample_seed = opts.verify_sample if (opts.verify_sample is not None and opts.verify_sample >= 0) \
            else random.SystemRandom().randrange(1 << 31)
        n = min(len(hits), max(20, int(math.ceil(len(hits) * 0.05))))
        for p in random.Random(sample_seed).sample(sorted(hits, key=lambda q: q.test.id), n):
            p.verify = True

    for p in plans:
        p.estimate = 0 if (p.rec is not None and not p.verify) else estimate_ms(p.test, p.grp, durations)
        p.need, p.need_src = reserve_bytes(p, peaks_mb)
    order = sorted(plans, key=lambda p: (-p.estimate, p.test.id))   # longest first

    # -- T780: memory-aware parallelism ------------------------------------------------------
    avail = available_ram_bytes()
    cpus = os.cpu_count() or 1
    jobs = opts.jobs if opts.jobs is not None else default_jobs(avail, cpus)
    budget = memory_budget(avail)
    print(mem_line(jobs, opts.jobs is not None, avail, cpus, budget), file=sys.stderr, flush=True)   # stderr: stdout stays stable
    sched = MemScheduler(budget, jobs)

    progress = Progress(len(plans), opts.heartbeat_s) if opts.progress else None

    def run_plan_inner(p):
        if glue is None:
            return execute_group(p.grp)
        if p.rec is not None and not p.verify:
            return hit_results(p)
        return glue.run_fresh(p, store=not p.verify)

    def run_plan(p):
        if progress is None:
            return run_plan_inner(p)
        progress.begin(p.test.id)
        res = run_plan_inner(p)
        measured = max((o.peak for _e, o, _ms in res), default=0)
        note = "reserved %.0f MB (%s)" % (p.need / MIB, p.need_src)
        if measured:
            note += " peak %.0f MB" % (measured / MIB)
        progress.done(p.test.id, res, note)
        return res

    results = []
    plan_results = {}
    if progress is not None:
        progress.start()
    try:
        for p, grp_res in zip(order, sched.run(order, run_plan, lambda q: q.need)):
            plan_results[id(p)] = grp_res
    finally:
        if progress is not None:
            progress.stop()

    mismatch = []
    if cache is not None:
        for p in plans:
            if p.verify:
                bad = [(e.label, o.state) for e, o, _ms in plan_results[id(p)] if e in p.real and o.state != "PASS"]
                if bad:
                    mismatch.append(p.test.id)
                    cache.delete_record(p.rec)
        if mismatch:
            # S6: the cache is suspect for this run: every other hit runs fresh, nothing is stored
            cache.write = False
            rerun = [p for p in plans if p.rec is not None and not p.verify]
            for p in rerun:
                p.need, p.need_src = reserve_bytes(p, peaks_mb, fresh=True)
            for p, grp_res in zip(rerun, MemScheduler(budget, jobs).run(
                    rerun, lambda q: glue.run_fresh(q, store=False), lambda q: q.need)):
                for e in p.grp:
                    e.cached = False
                plan_results[id(p)] = grp_res
    for p in plans:
        results.extend(plan_results[id(p)])
    results.sort(key=lambda r: (r[0].test.id, r[0].label))

    # durations (hits keep the recorded duration of the run that produced them)
    if not opts.bless:
        upd = {}
        pk_upd = {}
        for e, o, ms in results:
            if e.preset is not None or e.static_skip or o.state == "SKIP":
                continue
            upd.setdefault(e.test.id, {})[dkey(e.label)] = ms
            if o.peak > 0:   # measured in this run (a cache hit measured nothing)
                pk_upd[e.test.id] = max(pk_upd.get(e.test.id, 0.0), round(o.peak / MIB, 1))
        try:
            axtest_cache.save_durations(cache_dir, upd, pk_upd)
        except Exception:
            pass
    if cache is not None and cache.stored:
        try:
            cache.maintain()
        except Exception:
            pass

    cached_n = sum(1 for e, _o, _ms in results if e.cached)
    cache_lines = []
    if cache is not None:
        # CACHED = results reported without running; HITS = test ids with a valid entry (a hit drawn for the
        # S6 verification sample runs fresh and is not CACHED); MISS = cacheable ids without a valid entry
        miss_n = sum(1 for p in plans if p.cacheable and p.rec is None)
        cache_lines.append("CACHED %d HITS %d MISS %d UNCACHEABLE %d STORED %d dep_source=%s%s" % (
            cached_n, len(hits), miss_n, sum(1 for p in plans if not p.cacheable), cache.stored,
            glue.dep_mode, " (reads disabled: --no-cache)" if opts.no_cache else ""))
        if sample_seed is not None:
            cache_lines.append("VERIFY-SAMPLE seed=%d n=%d of %d hits" % (
                sample_seed, sum(1 for p in plans if p.verify), len(hits)))
        if mismatch:
            cache_lines.append("CACHE-MISMATCH %s (cache disabled for this run; finding against the cache)"
                               % " ".join(sorted(mismatch)))
        if cache.rejected:
            cache_lines.append("CACHE-REJECTED " + " ".join("%s=%d" % kv for kv in sorted(cache.rejected.items())))
        if cache.deleted_corrupt:
            cache_lines.append("CACHE-CORRUPT-DELETED %d" % cache.deleted_corrupt)

    baseline_lines = []
    base_doc = None
    if opts.baseline:
        try:
            base = read_baseline(native_path(opts.baseline))
        except OSError as e:
            print("axtest: cannot read baseline %s: %s" % (opts.baseline, e), file=sys.stderr)
            return 2
        new, now_passing = baseline_report(results, base)
        baseline_lines.append("BASELINE OK" if not new else "NEW FAILURES: " + " ".join(new))
        if now_passing:
            baseline_lines.append("BASELINE NOW PASSING: " + " ".join(now_passing))
        base_doc = {"file": opts.baseline, "ok": not new, "new_failures": new, "now_passing": now_passing}

    weak_entries = [e for e, o, _ms in results if is_weak_native_evidence(e, o)]
    line = total_line(results)
    listed_line = None
    if runner.windows_only is not None:
        listed_line = "WINDOWS-ONLY skipped %d (patterns %d)" % (
            sum(1 for _e, o, _ms in results if o.state == "SKIP" and o.msg.startswith("windows-only: ")),
            len(runner.windows_only))
    if opts.json:
        counts, fail, total = count(results)
        doc = {
            "schema": 1,
            "tool": "axtest",
            "compiler": runner.compiler.as_posix(),
            "features": sorted(runner.features),
            "results": [
                {"id": e.test.id, "mode": e.label, "state": o.state, "message": o.msg, "ms": ms,
                 "weak_native_evidence": is_weak_native_evidence(e, o), "cached": e.cached,
                 "peak_mb": round(o.peak / MIB, 1),
                 **({"rc": o.rc, "tail": o.tail or ""} if o.state in FAIL_STATES else {})}
                for e, o, ms in results
            ],
            "counts": {"total": total, "pass": counts["PASS"], "fail": fail, "skip": counts["SKIP"],
                       "xfail": counts["XFAIL"], "xpass": counts["XPASS"], "crash": counts["CRASH"],
                       "timeout": counts["TIMEOUT"], "weak_native": len(weak_entries), "cached": cached_n},
            "total_line": line,
            "memory": {"jobs": jobs, "jobs_explicit": opts.jobs is not None, "cpus": cpus,
                       "available_bytes": avail, "budget_bytes": budget,
                       "max_reserved_bytes": sched.max_bytes, "max_running": sched.max_running,
                       "oversize_alone": sched.oversize_alone},
        }
        if cache is not None:
            doc["cache"] = {
                "dir": cache_dir.as_posix(), "dep_source": glue.dep_mode, "read": cache.read,
                "gate": opts.gate, "cached": cached_n, "stored": cache.stored,
                "miss": miss_n,
                "uncacheable": sum(1 for p in plans if not p.cacheable),
                "sample_seed": sample_seed, "sample_n": sum(1 for p in plans if p.verify),
                "hits": len(hits), "mismatch": sorted(mismatch), "rejected": cache.rejected,
                "producer": cache.producer.as_dict(), "store_skipped": cache.store_skipped,
            }
        if base_doc is not None:
            doc["baseline"] = base_doc
        doc.update(doc_extra)
        sys.stdout.write(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
        sys.stdout.flush()
        for ln in cache_lines + baseline_lines + ([listed_line] if listed_line else []):
            print(ln, file=sys.stderr)
        print(line, file=sys.stderr)
    else:
        for e, o, ms in results:
            interesting = o.state in ("FAIL", "XPASS", "CRASH", "TIMEOUT")
            if not (interesting or opts.verbose):
                continue
            text = "%-7s %s" % (o.state, e.name)
            if o.msg:
                text += ": " + o.msg
            print(text)
            if opts.verbose and o.detail and o.detail != o.msg:
                for ln in o.detail.splitlines():
                    print("        " + ln)
        if opts.verbose:
            for e in weak_entries:
                print("%-7s %s" % ("WEAK", e.name))
        for ln in cache_lines + baseline_lines:
            print(ln)
        print("WEAK-NATIVE %d" % len(weak_entries))
        if listed_line:
            print(listed_line)
        print(line)
        sys.stdout.flush()
    _c, fail, _t = count(results)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
