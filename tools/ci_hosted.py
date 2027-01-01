#!/usr/bin/env python3
"""Hosted-CI test subset (T499f, T066a, ADR-0054 D1, ADR-0068): select, check and run hosted CI lists.

Python 3 standard library only (plus the sibling tools `axtest`, `axtest_affected`, `axtest_cache`).

    python tools/ci_hosted.py --check                          validate tests/ci-hosted.list and exit
    python tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list
                                                               validate the Linux hosted list and exit
    python tools/ci_hosted.py --dry-run                        print the selected test ids and exit
    python tools/ci_hosted.py --compiler build-ci/build/axiomc.exe
                                                               run the subset (axtest) and tools/archcheck.py

The lists `tests/ci-hosted.list` (Windows) and `tests/ci-hosted-linux.list` (Linux) have the line format of
`tests/smoke.list` plus group lines:

    always: <id>        an id that must run (every `always:` id of tests/smoke.list must appear here)
    id: <id>            one more id (e.g. a light selfhost id of the smoke pool)
    group: <dir>        every id under tests/<dir>/ (directory prefix, `/` boundary) that no rule excludes
    smoke-seed: <n>     the smoke draw of `axtest.py --smoke --seed <n>` (tests/smoke.list pools)
    exclude: <id>       an id removed by decision (heavy by measurement); the selection never depends on durations.json
    # ...               comment

Rules that remove an id from a `group:` / `smoke-seed:` expansion (an `always:` / `id:` line that hits one is an
error of the list, reported by --check):
    perf/**                          host-load sensitive timing tests
    baseline                         every id of _workspaces/baseline-failures.txt
    heavy selfhost                   `selfhost/**` ids that are no entry of tests/smoke.list (its pools hold the light
                                     ones)
    exclude: lines                   ids named in the list (measured heavy: --check reports an id whose recorded
                                     duration exceeds --heavy-s seconds and is not listed, when durations.json exists)
    host tools                       `skip-unless: tool <x>` tests, and `cmd:` tests whose script mentions GNU ld/gcc/
                                     clang/objdump/WSL/QEMU (tools a hosted runner does not give the test). Group and
                                     smoke expansion stays that conservative on every platform, so relaxing a tool
                                     never pulls in unmeasured ids; an explicitly named `always:`/`id:` test is the
                                     measured decision, and on Linux it may use the ubuntu runner's own tools
                                     (gcc/clang/readelf/objdump/ld/as/ar/objcopy) and tools its script guards with
                                     `which(...)`/`linux_tool(...)` (an optional leg that reports NOT-CHECKED when
                                     absent, e.g. qemu-aarch64). WSL/QEMU/MinGW/`*.exe` tools stay excluded.
    non-host target                  a `target:` directive naming another OS/arch (on Windows: linux/elf/...;
                                     on Linux: windows/win64/pe/coff/...)
    axiom0-internal                  `requires: axiom0-internal` (they test the C axiom0, not the compiler under test)

On Linux, `axtest.py` also skips tests listed in `tests/windows-only.list` as `SKIP (windows-only: ...)`.

`--check` also verifies the postconditions (no perf id, no baseline id in the selection), that every group matches
at least one id, and that the predicted wall time at `-j N` from the recorded durations (the axtest cache directory's
`durations.json`, absent on a fresh checkout: then the time bound is reported as UNVERIFIED) is within `--bound-min`.
Exit status: 0 ok, 1 problem(s) found / a test or archcheck failed, 2 usage or environment error.
"""

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

LIST_REL = "tests/ci-hosted.list"
LINUX_LIST_REL = "tests/ci-hosted-linux.list"
BASELINE_REL = "_workspaces/baseline-failures.txt"

DEFAULT_JOBS = 2
DEFAULT_TIMEOUT_SCALE = 3.0
DEFAULT_BOUND_MIN = 60.0
DEFAULT_HEAVY_S = 120.0

# Host tools a hosted runner gives a test no guarantee about (GNU binutils/GCC/Clang, WSL, QEMU).
# The ubuntu-latest Linux runner does provide these; they are allowed only for explicitly named ids (see above).
LINUX_RUNNER_TOOLS = frozenset(("gcc", "clang", "readelf", "objdump", "ld", "as", "ar", "objcopy"))
HOST_TOOL_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?:wsl(?:\.exe)?|qemu[-_a-z0-9]*|objdump(?:\.exe)?|gcc(?:\.exe)?|clang(?:\+\+)?(?:\.exe)?"
    r"|x86_64-w64-mingw32[-a-z0-9]*|readelf|ld\.lld|lld-link)(?![A-Za-z0-9_-])", re.I)
# `ld` is also an ordinary word/substring: count it only as a command name (quoted, `which`-ed, or first on a line).
LD_COMMAND_RE = re.compile(r"""(?:["']|which\(|^\s*)(?:ld|ld\.exe)["'\s)]""", re.M)
NON_WINDOWS_TARGET_RE = re.compile(r"linux|elf|aarch64|arm64|riscv|wasm|darwin|macos|qemu", re.I)
NON_LINUX_TARGET_RE = re.compile(r"\b(?:windows|win64|pe|coff|aarch64|arm64|riscv|wasm|darwin|macos|qemu)\b", re.I)
# An availability guard in an oracle script: the leg using that tool is optional (NOT-CHECKED when absent).
TOOL_GUARD_RE = re.compile(r"""(?:which|linux_tool)\(\s*["']([A-Za-z0-9_.-]+)["']""")
SCRIPT_TOKEN_RE = re.compile(r"[\w{}./-]+\.(?:py|sh|ps1)\b")


def infer_platform(list_path, explicit=None):
    """Return 'windows' or 'linux' for a CI list file."""
    if explicit in ("windows", "linux"):
        return explicit
    return "linux" if "linux" in Path(list_path).name.lower() else "windows"


class ListError(Exception):
    pass


class CiList:
    def __init__(self):
        self.always = []          # (line, id)
        self.ids = []             # (line, id)
        self.groups = []          # (line, dir)
        self.smoke_seed = None    # (line, seed)
        self.excludes = []        # (line, id)


def parse_list(text):
    """Parse the text of tests/ci-hosted.list; raises ListError with every malformed line."""
    cl = CiList()
    problems = []
    for ln, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"^(always|id|group|smoke-seed|exclude):\s*(\S+)\s*$", s)
        if not m:
            problems.append("line %d: expected `always: <id>`, `id: <id>`, `group: <dir>`, `smoke-seed: <n>` or `exclude: <id>`" % ln)
            continue
        kind, val = m.group(1), m.group(2)
        if kind == "always":
            cl.always.append((ln, val))
        elif kind == "id":
            cl.ids.append((ln, val))
        elif kind == "exclude":
            cl.excludes.append((ln, val))
        elif kind == "group":
            val = val.strip("/")
            if not val or ".." in val.split("/") or val.startswith("tests/"):
                problems.append("line %d: group `%s` must be a directory path relative to tests/" % (ln, val))
            else:
                cl.groups.append((ln, val))
        else:
            if not re.fullmatch(r"\d+", val):
                problems.append("line %d: smoke-seed must be a non-negative integer" % ln)
            elif cl.smoke_seed is not None:
                problems.append("line %d: smoke-seed given twice" % ln)
            else:
                cl.smoke_seed = (ln, int(val))
    if problems:
        raise ListError("; ".join(problems))
    return cl


def read_ids_file(path):
    """First column of every non-comment line (baseline-failures.txt, id files)."""
    out = set()
    p = Path(path)
    if not p.is_file():
        return out
    for line in p.read_bytes().decode("utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.add(line.split()[0])
    return out


def script_texts(test):
    """Text of a test file and of the scripts its `cmd:` line names (looked up next to the test and from the root)."""
    texts = []
    path = Path(test.path)
    files = [path] if path.is_file() else []
    for _ln, raw in test.dirs.get("cmd", []):
        for tok in SCRIPT_TOKEN_RE.findall(raw):
            name = tok.replace("{test_dir}", "").lstrip("/")
            base = path.parent if path.is_file() else path
            for cand in (base / name, ROOT / name, base / Path(name).name):
                if cand.is_file():
                    files.append(cand)
                    break
    for f in files:
        try:
            texts.append(f.read_bytes().decode("utf-8", "replace"))
        except OSError:
            pass
    return texts


def tool_family(name):
    """Normalize a mentioned tool name to its family (`qemu-aarch64` -> `qemu`, `clang++` -> `clang`).

    A `.exe` name keeps its suffix: `objdump.exe` is not the Linux runner's objdump."""
    n = name.lower()
    if n.endswith(".exe"):
        return n
    if n.startswith("qemu"):
        return "qemu"
    if "mingw" in n:
        return "mingw"
    if n.startswith("clang"):
        return "clang"
    if n.startswith("gcc"):
        return "gcc"
    return n


def host_tools_mentioned(texts):
    """Host-tool families a test script mentions (comment lines dropped: prose must not exclude a test)."""
    tools = set()
    for t in texts:
        body = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith(("#", "//")))
        tools.update(tool_family(m.group(0)) for m in HOST_TOOL_RE.finditer(body))
        if LD_COMMAND_RE.search(body):
            tools.add("ld")
    return tools


def host_tools_guarded(texts):
    """Tool families whose use the script guards with `which(...)`/`linux_tool(...)` (optional legs)."""
    tools = set()
    for t in texts:
        body = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith(("#", "//")))
        tools.update(tool_family(m.group(1)) for m in TOOL_GUARD_RE.finditer(body))
    return tools


def mentions_host_tool(texts):
    return bool(host_tools_mentioned(texts))


def exclusion(test, baseline, smoke_ids, listed_excludes=(), platform="windows", explicit=False):
    """Reason why the id may not run on the hosted runner, or None.

    `explicit` is an `always:`/`id:` line naming this test: on Linux such a test may use the runner's
    own tools and availability-guarded optional legs. Group/smoke expansion (`explicit=False`) keeps
    the conservative host-tool exclusion on every platform, so no unmeasured id is pulled in."""
    tid = test.id
    if tid.startswith("perf/"):
        return "perf/**"
    if tid in baseline:
        return "baseline-failure"
    if tid.startswith("selfhost/") and tid not in smoke_ids:
        return "heavy-selfhost"
    if tid in listed_excludes:
        return "listed-exclude"
    if "axiom0-internal" in test.requires:
        return "requires axiom0-internal"
    if test.target:
        if platform == "linux" and NON_LINUX_TARGET_RE.search(test.target):
            return "non-linux target"
        if platform != "linux" and NON_WINDOWS_TARGET_RE.search(test.target):
            return "non-windows target"
    runner_tools = LINUX_RUNNER_TOOLS if (explicit and platform == "linux") else frozenset()
    for what, name in test.skip_unless:
        if what == "tool" and tool_family(name) not in runner_tools:
            return "host tool %s" % name
    if test.kind == "exec" or test.dirs.get("cmd"):
        texts = script_texts(test)
        mentioned = host_tools_mentioned(texts)
        if mentioned:
            if not runner_tools:
                return "host tool (GNU ld/gcc/clang/objdump/WSL/QEMU)"
            unavailable = sorted(mentioned - runner_tools - host_tools_guarded(texts))
            if unavailable:
                return "host tool %s (not on the Linux runner, unguarded)" % "/".join(unavailable)
    return None


def durations_ms(durations, tid):
    v = durations.get(tid)
    if not v:
        return None
    return sum(int(x) for x in v.values())


class Selection:
    def __init__(self):
        self.ids = []                  # sorted selected ids
        self.problems = []
        self.notes = []
        self.excluded = {}             # reason -> count (group/smoke expansion only)
        self.est_s = None
        self.unknown = []              # selected ids without a recorded duration
        self.group_counts = {}


def load_context(root, cache_dir=None):
    import axtest
    import axtest_affected
    import axtest_cache
    root = Path(root).resolve()
    tests = axtest.discover(root / "tests")
    cdir = Path(cache_dir) if cache_dir else axtest_cache.default_cache_dir(root)
    durations = axtest_cache.load_durations(cdir)
    return axtest, axtest_affected, tests, durations


def select_ids(root, tests, durations, cl, baseline, heavy_s, jobs, bound_min, axtest_affected,
               platform="windows", list_label=LIST_REL):
    """Expand the list into a Selection (problems = errors of the list, notes = informational)."""
    sel = Selection()
    by_id = {t.id: t for t in tests}
    smoke = axtest_affected.read_smoke(root)
    for p in smoke.problems:
        sel.problems.append(p)
    smoke_ids = set(axtest_affected.all_smoke_ids(root))

    chosen = {}                              # id -> origin

    listed_excludes = {tid for _ln, tid in cl.excludes}
    for ln, tid in cl.excludes:
        if tid not in by_id:
            sel.problems.append("%s: line %d: exclude of unknown test id %s" % (list_label, ln, tid))

    def excl(tid, explicit=False):
        return exclusion(by_id[tid], baseline, smoke_ids, listed_excludes, platform=platform, explicit=explicit)

    # explicit ids: must exist and must not be excluded (a list error, not a silent drop)
    for kind, entries in (("always", cl.always), ("id", cl.ids)):
        for ln, tid in entries:
            if tid not in by_id:
                sel.problems.append("%s: line %d: unknown test id %s" % (list_label, ln, tid))
                continue
            why = excl(tid, explicit=True)
            if why:
                sel.problems.append("%s: line %d: %s %s is excluded by rule `%s`" % (list_label, ln, kind, tid, why))
                continue
            chosen.setdefault(tid, "%s:%d" % (kind, ln))

    # every `always:` id of tests/smoke.list must be listed
    listed = {tid for _ln, tid in cl.always}
    for a in smoke.always:
        if a not in listed:
            sel.problems.append("%s: missing `always: %s` (an always: id of tests/smoke.list)" % (list_label, a))

    # groups
    for ln, g in cl.groups:
        members = [t.id for t in tests if t.id == g or t.id.startswith(g + "/")]
        if not members:
            sel.problems.append("%s: line %d: group %s matches no test" % (list_label, ln, g))
            continue
        kept = 0
        for tid in members:
            why = excl(tid)
            if why:
                key = why.split(" (")[0]
                sel.excluded[key] = sel.excluded.get(key, 0) + 1
                continue
            chosen.setdefault(tid, "group:%s" % g)
            kept += 1
        sel.group_counts[g] = (kept, len(members),
                               sum(durations_ms(durations, t) or 0 for t in members if t in chosen and chosen[t] == "group:%s" % g) / 1000.0)
        if kept == 0:
            sel.problems.append("%s: line %d: every id of group %s is excluded" % (list_label, ln, g))

    # the fixed-seed smoke draw
    if cl.smoke_seed is not None:
        ln, seed = cl.smoke_seed
        try:
            sm = axtest_affected.smoke_select(root, tests, seed)
        except axtest_affected.AffectedError as e:
            sel.problems.append("%s: line %d: smoke draw failed: %s" % (list_label, ln, e))
            sm = None
        if sm is not None:
            for tid in sm.ids:
                why = excl(tid)
                if why:
                    sel.excluded[why.split(" (")[0]] = sel.excluded.get(why.split(" (")[0], 0) + 1
                    sel.notes.append("smoke draw seed %d: %s dropped (%s)" % (seed, tid, why))
                    continue
                chosen.setdefault(tid, "smoke-seed:%d" % seed)

    sel.ids = sorted(chosen)

    # heavy by measurement: an id recorded above heavy_s must carry an `exclude:` line (the selection itself never
    # depends on durations.json, so a fresh checkout selects exactly what this machine does)
    for tid in sel.ids:
        ms = durations_ms(durations, tid)
        if ms is not None and ms > heavy_s * 1000:
            sel.problems.append("id %s was recorded at %.0f s (> %.0f s): add `exclude: %s` to %s"
                                % (tid, ms / 1000.0, heavy_s, tid, list_label))

    # postconditions (ADR-0054 D1): independent of how the rules above are written
    for tid in sel.ids:
        if tid.startswith("perf/"):
            sel.problems.append("selection contains perf id %s" % tid)
        if tid in baseline:
            sel.problems.append("selection contains baseline id %s" % tid)

    # predicted time (same model as the smoke bound: total / jobs, but never below the longest id)
    total = 0
    longest = 0
    for tid in sel.ids:
        ms = durations_ms(durations, tid)
        if ms is None:
            sel.unknown.append(tid)
            continue
        total += ms
        longest = max(longest, ms)
    sel.est_s = max(total / 1000.0 / jobs, longest / 1000.0)
    if not durations:
        sel.notes.append("time bound UNVERIFIED: no durations.json in the axtest cache directory (fresh checkout)")
    elif sel.unknown:
        sel.notes.append("time bound covers %d of %d ids; %d id(s) have no recorded duration"
                         % (len(sel.ids) - len(sel.unknown), len(sel.ids), len(sel.unknown)))
    if durations and sel.est_s > bound_min * 60:
        sel.problems.append("predicted wall time %.1f min at -j %d exceeds the %.0f min bound"
                            % (sel.est_s / 60.0, jobs, bound_min))
    return sel


def build_parser():
    ap = argparse.ArgumentParser(description="Hosted-CI test subset (tests/ci-hosted.list).")
    ap.add_argument("--root", default=str(ROOT), help="repository root (default: parent of tools/)")
    ap.add_argument("--list-file", default=None, help="list file (default tests/ci-hosted.list under --root)")
    ap.add_argument("--platform", choices=("auto", "windows", "linux"), default="auto",
                    help="target host platform for target-exclusion rules (default: infer from list name)")
    ap.add_argument("--baseline", default=None, help="baseline file (default _workspaces/baseline-failures.txt)")
    ap.add_argument("--cache-dir", default=None, help="axtest cache directory holding durations.json")
    ap.add_argument("--check", action="store_true", help="validate the list and exit")
    ap.add_argument("--dry-run", action="store_true", help="print the selected ids and exit")
    ap.add_argument("--compiler", default=None, help="compiler under test (required to run the tests)")
    ap.add_argument("--build-dir", default=None, help="passed to axtest --build-dir (default: directory of --compiler)")
    ap.add_argument("-j", "--jobs", type=int, default=DEFAULT_JOBS)
    ap.add_argument("--timeout-scale", type=float, default=DEFAULT_TIMEOUT_SCALE)
    ap.add_argument("--bound-min", type=float, default=DEFAULT_BOUND_MIN,
                    help="predicted wall-time bound of the subset in minutes (default %d)" % DEFAULT_BOUND_MIN)
    ap.add_argument("--heavy-s", type=float, default=DEFAULT_HEAVY_S,
                    help="ids with a recorded duration above this many seconds are heavy (default %d)" % DEFAULT_HEAVY_S)
    ap.add_argument("--out-dir", default="build-ci/logs",
                    help="where the id file, the axtest/archcheck logs and the summary go (default build-ci/logs)")
    return ap


def say(text):
    print(text, flush=True)


def run_logged(cmd, log_path, cwd):
    """Run cmd, mirror its output to stdout and to log_path (bytes kept as is); return the exit status."""
    with open(log_path, "wb") as log:
        p = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
        for chunk in iter(lambda: p.stdout.readline(), b""):
            log.write(chunk)
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
        return p.wait()


def failure_annotations(text, limit=9):
    """GitHub error annotations naming the failed tests of an axtest log. Logs need a login to read, annotations
    do not; GitHub keeps ten per step, so the last one counts the rest."""
    esc = lambda t: t.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    failed = re.findall(r"^((?:FAIL|XPASS|CRASH|TIMEOUT) +\S.*?)\r?$", text, re.M)
    out = ["::error::%s" % esc(f[:400]) for f in failed[:limit]]
    if len(failed) > limit:
        out.append("::error::and %d more failed tests" % (len(failed) - limit))
    return out


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass
    ap = build_parser()
    opts = ap.parse_args(argv)
    if opts.jobs < 1 or opts.timeout_scale <= 0 or opts.bound_min <= 0:
        ap.error("-j, --timeout-scale and --bound-min must be positive")
    root = Path(opts.root).resolve()
    list_path = Path(opts.list_file) if opts.list_file else root / LIST_REL
    if not list_path.is_file():
        print("ci_hosted: %s does not exist" % list_path, file=sys.stderr)
        return 2
    try:
        list_label = list_path.resolve().relative_to(root).as_posix()
    except ValueError:
        list_label = str(list_path)
    platform = infer_platform(list_path, None if opts.platform == "auto" else opts.platform)
    try:
        cl = parse_list(list_path.read_bytes().decode("utf-8"))
    except ListError as e:
        print("ci_hosted: %s: %s" % (list_label, e), file=sys.stderr)
        return 1
    baseline = read_ids_file(opts.baseline if opts.baseline else root / BASELINE_REL)

    _axtest, axtest_affected, tests, durations = load_context(root, opts.cache_dir)
    sel = select_ids(root, tests, durations, cl, baseline, opts.heavy_s, opts.jobs, opts.bound_min, axtest_affected,
                     platform=platform, list_label=list_label)

    say("CI-HOSTED %d ids (always %d, id %d, groups %d, smoke-seed %s); baseline ids known %d"
        % (len(sel.ids), len(cl.always), len(cl.ids), len(cl.groups),
           cl.smoke_seed[1] if cl.smoke_seed else "-", len(baseline)))
    say("CI-HOSTED list %s (platform %s)" % (list_label, platform))
    for g, (kept, total, secs) in sorted(sel.group_counts.items()):
        say("CI-HOSTED group %-34s %5d of %5d  %6.0f s recorded" % (g, kept, total, secs))
    for reason, n in sorted(sel.excluded.items()):
        say("CI-HOSTED excluded %-30s %5d" % (reason, n))
    say("CI-HOSTED predicted wall time %.1f min at -j %d (bound %.0f min)%s"
        % (sel.est_s / 60.0, opts.jobs, opts.bound_min,
           " UNVERIFIED (no recorded durations)" if not durations else
           (" (%d id(s) without a recorded duration)" % len(sel.unknown) if sel.unknown else "")))
    for n in sel.notes:
        say("CI-HOSTED NOTE %s" % n)
    for p in sel.problems:
        say("CI-HOSTED PROBLEM %s" % p)

    if opts.dry_run:
        for tid in sel.ids:
            say(tid)
        return 1 if sel.problems else 0
    if opts.check:
        say("CI-HOSTED CHECK %s" % ("OK" if not sel.problems else "FAILED (%d problem(s))" % len(sel.problems)))
        return 1 if sel.problems else 0
    if sel.problems:
        say("CI-HOSTED CHECK FAILED (%d problem(s)); not running" % len(sel.problems))
        return 1
    if not opts.compiler:
        print("ci_hosted: --compiler is required to run the subset", file=sys.stderr)
        return 2
    compiler = Path(opts.compiler)
    if not compiler.is_file():
        print("ci_hosted: compiler %s not found" % compiler, file=sys.stderr)
        return 2

    out_dir = Path(opts.out_dir)
    if not out_dir.is_absolute():
        out_dir = root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    # Some tests (e.g. conformance/p11/e11_6_async_io/*) write scratch files under build/ relative to root.
    (root / "build").mkdir(exist_ok=True)
    id_file = out_dir / "ci-hosted-ids.txt"
    id_file.write_bytes(("\n".join(sel.ids) + "\n").encode("utf-8"))

    axtest_cmd = [sys.executable, str(HERE / "axtest.py"), "--compiler", str(compiler),
                  "--exclude-requires", "axiom0-internal", "-j", str(opts.jobs),
                  "--timeout-scale", repr(float(opts.timeout_scale)), "--no-cache", "--id-file", str(id_file)]
    if opts.build_dir:
        axtest_cmd += ["--build-dir", opts.build_dir]
    say("CI-HOSTED run: %s" % " ".join(axtest_cmd))
    t0 = time.time()
    rc_tests = run_logged(axtest_cmd, out_dir / "axtest.log", root)
    t_tests = time.time() - t0
    say("CI-HOSTED axtest exit %d after %.1f min" % (rc_tests, t_tests / 60.0))
    if rc_tests != 0 and os.environ.get("GITHUB_ACTIONS"):
        for ln in failure_annotations((out_dir / "axtest.log").read_text(encoding="utf-8", errors="replace")):
            say(ln)

    arch = root / "tools" / "archcheck.py"
    rc_arch = 0
    if arch.is_file():
        t1 = time.time()
        rc_arch = run_logged([sys.executable, str(arch)], out_dir / "archcheck.log", root)
        say("CI-HOSTED archcheck exit %d after %.1f s" % (rc_arch, time.time() - t1))
    else:
        say("CI-HOSTED archcheck: tools/archcheck.py not present, skipped")

    rc = 0 if (rc_tests == 0 and rc_arch == 0) else 1
    say("CI-HOSTED %s (axtest %d, archcheck %d)" % ("PASS" if rc == 0 else "FAIL", rc_tests, rc_arch))
    return rc


if __name__ == "__main__":
    sys.exit(main())
