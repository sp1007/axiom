#!/usr/bin/env python3
"""axtest_cache - the sound incremental per-test result cache of tools/axtest.py (T437a, ADR-0041 §4).

A cache entry lets a later run report a PASS without executing the test. The soundness conditions S1-S8 of
ADR-0041 §4 are implemented here; the runner (tools/axtest.py) only decides which test groups are looked up
and hands the results back for storing.

Layout of `<cache-dir>` (default: `<main checkout>/_workspaces/artifacts/axtest-cache/`, git-ignored):

    entries/<pk[:2]>/<prekey>/<fullkey>.json   one file per entry (S7), written atomically (temp + rename)
    deps-index/<sha256(test id)[:2]>/<sha256(test id)>.json   newest exact dependency list per test id
                                                (used by `--affected` rule 1)
    probe.json        `--dep-file` support per compiler binary hash (S2 probe)
    durations.json    per-id/per-mode durations in ms (longest-first scheduling, `--smoke --check`)
    gc.json, gc.lock  where the next size maintenance starts, and the lock that keeps it to one run (T799c)

Size limit (S7, T799c). No run walks the whole cache. `entries/` is split into units by the leading hex digits
of the prekey (4096 units at the default limit), which sha256 fills evenly; every unit may hold `limit / units`
bytes. A run that stored entries visits the next few units (at least UNIT_SHARE entries looked at per entry
stored, for a time that depends on what the run stored, not on the cache size) and, in a unit over its share,
deletes the longest unused entries. A hit renews an entry, so entries of compilers that no longer exist age
out first. `gc.json` only says where to go on: losing or damaging it costs nothing but the order.
`python tools/axtest_cache.py size|prune|clear` shows the size, prunes all units or empties the cache.

What may be deleted (T799c). `--cache-dir` can name any directory, so every deletion goes through
`_delete_owned`: only a path with exactly the layout above (hex shard, hex key folder, entry or temp name),
reached without a link or junction, and a directory only when it is empty. Everything else stays. `prune` and
`clear` refuse a directory that does not look like a cache.

Key (S1). `prekey = sha256(canonical(pre-material))`, where the pre-material holds everything that is known
before the run: schema version, sha256 of the compiler binary, sha256 of every runner module
(`tools/axtest*.py`), test id, test kind and the labels (modes) of the cached entries, the features the
compiler advertises, the behaviour-changing runner options (`--std-root`, `--timeout-scale`, `--exe-suffix`,
`--exclude-requires`), the environment the runner passes (`AXIOM_STD` and every `AXIOM*`/`AX_*` variable), the
argv determinants (input argument, flags, program args), the test file bytes (a project test: its whole tree),
every expectation file (golden siblings, `stdout-file:`), the host platform tag and the dependency source.
`fullkey = sha256(canonical(prekey, dependency list with the sha256 of every dependency))`. The dependency list
is either the compiler-reported list (`dep_source: exact`, `--dep-file`, S2) or the sound superset
(`dep_source: superset`): the test directory tree, the input file's directory tree when the input lies
outside it, the whole std root, every `cache-inputs:` path, and the presence/bytes of `axiom.toml` in every
ancestor directory of the test up to the repository root. An exact list is extended by the name listing of
every directory that holds a dependency (a file created next to a loaded module can change module
resolution) and by the same `axiom.toml` markers.

Lookup: the candidates under `entries/<prekey>/` are re-validated by recomputing the full key from the
current bytes of the dependencies recorded in each candidate; a candidate whose recomputed key differs is a
miss (it may still be valid for another checkout and is left for LRU pruning). An unreadable or
inconsistent file is a miss and is deleted (S7).

Assumption A1 (recorded in the T437a report): a test result does not depend on the absolute path of the
checkout (the root path is not part of the key, so snapshots share entries). The verification sample (S6)
is the guard against violations.

Python 3 standard library only.
"""

import hashlib
import json
import os
import platform
import random
import re
import stat
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

SCHEMA = 1
MAX_CANDIDATES = 8
DEFAULT_MAX_BYTES = 1 << 30           # LRU bound of the entries/ tree (1 GiB)
UNIT_MIN_BYTES = 1 << 16              # T799c: split entries/ only as far as a unit still gets this share
UNIT_KEEP = 0.8                       # a unit over its share is cut down to this part of it
UNIT_SHARE = 8                        # entries looked at per entry the run stored
MAINTAIN_SECONDS = 1.0                # time for one run's maintenance: this ...
MAINTAIN_SECONDS_PER_STORE = 0.1      # ... plus this per entry it stored (a unit once begun is finished)
STALE_SECONDS = 3600                  # age of a left-over temp file or an empty prekey directory to remove
NONDET_STD_DIRS = ("thread", "sync", "async", "time")   # S4: scheduling and timing are not inputs
# Std files the compiler loads without any `std.` text in the program (T437b, ADR-0042 §5 G2): the core
# files of `project_append_std_core_files` and `project_append_std_host_if_needed` in compiler/driver/opts.ax
# and the `future` lang-item modules of `pipe_append_std_future_files_if_needed` in compiler/driver/pipeline.ax.
# `core/host.ax` is loaded only when the program text contains `host`; it is listed unconditionally (superset).
# tests/driver/dep_file/check_dep_file.py checks this list against the real `--dep-file` output.
IMPLICIT_STD_FILES = ("core/option.ax", "core/result.ax", "core/prelude.ax", "core/host.ax",
                      "future/mod.ax", "future/block_on.ax")
NONDET_SOURCE_RE = re.compile(r"\bstd\.(?:thread|sync|async|time)\b|\basync\b|\bawait\b|\bspawn\b")
STD_REF_RE = re.compile(r"\bstd(?:\.[A-Za-z_][A-Za-z0-9_]*)+")
TREE_SKIP = {".git"}
# S4, OS thread/sync/timer/clock/environment/randomness/process bindings (T437a QA F3, F5).
#
# Deny by default, derived structurally from the sources (no list of "bad" names): a *leaf binding* is a function
# whose behaviour the program text does not define --
#   * a function declared inside an `extern "<abi>" { ... }` block, or a body-less `extern "<abi>" fn X(...);`
#     (OS / C FFI, e.g. `CreateThread`, `GetTickCount64`, `Sleep`);
#   * an `@intrinsic` function (compiler/host intrinsics, e.g. `monotonic_ns`, `size_of`);
#   * a host provider `__ax_host_<name>` (defined in std/sys/**, bound to intrinsic `<name>` by the compiler),
#     and any mention of `__ax_host_<name>` (normalised to `<name>`).
# A leaf binding is deterministic only when its name is in DETERMINISTIC_BINDINGS below (a positive list of
# memory/layout, heap, process-exit, console/file output, file-system and argument bindings whose results depend
# only on the program and the files the test controls). Every other leaf binding -- whatever its name, including
# any binding added later -- is nondeterministic (threads, sync/futex, sleep/wait, clocks/counters,
# environment, process ids, module paths/handles, randomness, dynamic loading...). A test is never cached when
#   1. its own sources declare a leaf binding that is not on the list (FFI, `@intrinsic`, `__ax_host_*`), or
#      mention a nondeterministic leaf binding declared anywhere in std (or `__ax_host_<nondet>`), or import one;
#   2. a std file it reaches (transitively, through `std.a.b` module references) *uses* a nondeterministic leaf
#      binding: mentions it other than in its own declaration (call, `use` re-export, alias, function value);
#   3. (exact dependency lists) a reported dependency lies under std/{thread,sync,async,time} or is a std file
#      that uses a nondeterministic leaf binding (rule 2 applied to the loaded file itself).
# The old word filter (`nondet_name`) is kept as an extra net for imported names.
DETERMINISTIC_BINDINGS = frozenset({
    # layout / memory / object intrinsics (values depend only on the program)
    "size_of", "align_of", "needs_drop", "address_of", "address_of_mut", "ptr_copy", "ptr_copy_nonoverlapping",
    "ptr_write_bytes", "drop_in_place", "forget", "transmute", "zeroed", "uninit", "type_name", "type_id",
    "unreachable", "abort", "panic", "assert", "debug_assert", "null", "null_mut", "is_null", "ptr_add",
    "ptr_sub", "ptr_offset",
    # heap (the program's own allocations)
    "heap_alloc", "heap_free", "heap_realloc", "allocate", "deallocate", "reallocate",
    "HeapAlloc", "HeapFree", "HeapReAlloc", "GetProcessHeap", "LocalFree",
    # console / standard streams output and process exit
    "stdio", "write", "print", "print_int", "exit", "ExitProcess", "GetStdHandle", "WriteFile", "WriteConsoleW",
    "GetConsoleMode",
    # files and directories the test itself creates/reads (contents are inputs of the test)
    "open", "read", "close", "file_size", "remove", "mkdir", "metadata", "dir_open", "dir_next", "dir_close",
    "CreateFileW", "ReadFile", "SetFilePointer", "GetFileSizeEx", "DeleteFileW", "CreateDirectoryW",
    "RemoveDirectoryW", "DeleteFileA", "CreateFileA", "FindFirstFileW", "FindNextFileW", "FindClose", "GetFileAttributesExW", "CloseHandle",
    "GetLastError",
    # command-line arguments (fixed by the test's directives)
    "args_count", "arg", "GetCommandLineW", "CommandLineToArgvW",
    # pure C library functions used by FFI tests
    "strlen", "strcmp", "strncmp", "memcpy", "memmove", "memset", "memcmp", "abs", "labs", "llabs", "lstrlenW",
    "lstrlenA", "MultiByteToWideChar", "WideCharToMultiByte",
})
HOST_PROVIDER_PREFIX = "__ax_host_"
IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
COMMENT_RE = re.compile(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/', re.S)
EXTERN_BLOCK_RE = re.compile(r'\bextern\s+"[^"\n]*"\s*\{')
EXTERN_FN_RE = re.compile(r'\bextern\s+"[^"\n]*"\s+fn\s+(' + IDENT + r')\s*(?:<[^>{;]*>)?\s*\([^){;]*\)[^{;]*;')
INTRINSIC_FN_RE = re.compile(r"@intrinsic\b(?:\s*\([^)]*\))?(?:\s+@" + IDENT + r"(?:\s*\([^)]*\))?)*\s+"
                             r"(?:pub(?:\s*\([^)]*\))?\s+)?(?:(?:unsafe|const|async|extern\s+\"[^\"\n]*\")\s+)*"
                             r"fn\s+(" + IDENT + r")")
HOST_NAME_RE = re.compile(r"(?<![A-Za-z0-9_])" + HOST_PROVIDER_PREFIX + r"([A-Za-z0-9_]+)")
FN_NAME_RE = re.compile(r"\bfn\s+(" + IDENT + r")")
NONDET_WORDS = {"time", "times", "clock", "tick", "ticks", "counter", "monotonic", "env", "environment",
                "getenv", "random", "rand", "pid", "perf", "performance", "timeout", "timed", "rdtsc",
                "thread", "sleep", "wait", "futex", "yield", "spawn", "join"}
NAME_WORD_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+")
USE_LAST_RE = re.compile(r"\buse\s+[A-Za-z_][A-Za-z0-9_.]*\.([A-Za-z_][A-Za-z0-9_]*)")


def nondet_name(name):
    """A name about time/clock/environment/randomness/process id/threads, judged by its words
    (`GetTickCount64` -> get tick count 64, `env_get`, `GetCurrentThreadId`), so that e.g.
    `capability_grant_check_runtime` does not match. Only an extra net; the sound rule is deny-by-default."""
    words = [w.lower() for w in NAME_WORD_RE.findall(name)]
    return any(w in NONDET_WORDS for w in words) or "processid" in "".join(words)


def binding_key(name):
    """`__ax_host_monotonic_ns` -> `monotonic_ns` (a host provider implements the intrinsic of that name)."""
    return name[len(HOST_PROVIDER_PREFIX):] if name.startswith(HOST_PROVIDER_PREFIX) else name


# pure integer/pointer arithmetic intrinsics, one per primitive type (`wrapping_add_u64`, `count_ones_u8`, ...)
DETERMINISTIC_BINDING_RE = re.compile(
    r"(?:(?:wrapping|checked|saturating|overflowing|unchecked|exact)_(?:add|sub|mul|neg|div|rem|shl|shr|abs|pow)"
    r"|rotate_left|rotate_right|count_ones|count_zeros|leading_zeros|trailing_zeros|leading_ones|trailing_ones"
    r"|swap_bytes|reverse_bits|bswap|ctpop|ctlz|cttz|to_le|to_be|from_le|from_be)"
    r"(?:_(?:[iu](?:8|16|32|64|128|size)|f32|f64))?")


def binding_is_deterministic(name):
    k = binding_key(name)
    return k in DETERMINISTIC_BINDINGS or bool(DETERMINISTIC_BINDING_RE.fullmatch(k))


def strip_comments(text):
    """Source text without comments (string literals kept: `extern "system"` needs them); newlines kept."""
    def sub(m):
        s = m.group(0)
        if s.startswith('"'):
            return s
        return "\n" * s.count("\n") or " "
    return COMMENT_RE.sub(sub, text)


def _block_end(code, open_pos):
    """Index just after the `}` matching the `{` at open_pos (string literals skipped), or len(code)."""
    depth = 0
    i = open_pos
    n = len(code)
    while i < n:
        ch = code[i]
        if ch == '"':
            i += 1
            while i < n and code[i] != '"':
                i += 2 if code[i] == "\\" else 1
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def leaf_bindings(text):
    """{name: kind} of every leaf binding a source file declares (see the S4 comment): extern-block functions,
    body-less `extern "abi" fn`, `@intrinsic` functions and `__ax_host_*` providers (names as written)."""
    code = strip_comments(text)
    out = {}
    for m in EXTERN_BLOCK_RE.finditer(code):
        end = _block_end(code, m.end() - 1)
        for n in FN_NAME_RE.findall(code[m.end():end]):
            out.setdefault(n, "extern")
    for n in EXTERN_FN_RE.findall(code):
        out.setdefault(n, "extern")
    for n in INTRINSIC_FN_RE.findall(code):
        out.setdefault(n, "intrinsic")
    for n in FN_NAME_RE.findall(code):
        if n.startswith(HOST_PROVIDER_PREFIX):
            out.setdefault(n, "host-provider")
    return out


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def posix_rel(path, root):
    """`path` relative to `root` with forward slashes, or the absolute posix path when outside."""
    p = Path(path)
    try:
        return p.resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def platform_tag():
    return "%s|%s|%s" % (platform.system(), platform.version(), platform.machine())


def git(root, *args):
    try:
        r = subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace")


def main_checkout(root):
    """The main working tree of the repository that `root` belongs to (a snapshot is a git worktree);
    `root` itself when it is not a git checkout."""
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if common:
        p = Path(common.strip())
        if p.name == ".git" and p.parent.is_dir():
            return p.parent
    return Path(root)


def default_cache_dir(root):
    return main_checkout(root) / "_workspaces" / "artifacts" / "axtest-cache"


# ----------------------------------------------------------------------------------------------
# Hashing with an in-process memo (one run; keyed by path, size and mtime)
# ----------------------------------------------------------------------------------------------

class Hasher:
    def __init__(self):
        self._files = {}
        self._lock = threading.Lock()

    def file(self, path):
        """sha256 of a file, or None when it does not exist / is not a file."""
        p = str(path)
        try:
            st = os.stat(p)
        except OSError:
            return None
        if not os.path.isfile(p):
            return None
        sig = (st.st_size, st.st_mtime_ns)
        with self._lock:
            got = self._files.get(p)
        if got is not None and got[0] == sig:
            return got[1]
        h = hashlib.sha256()
        try:
            with open(p, "rb") as f:
                while True:
                    b = f.read(1 << 20)
                    if not b:
                        break
                    h.update(b)
        except OSError:
            return None
        d = h.hexdigest()
        with self._lock:
            self._files[p] = (sig, d)
        return d

    def tree(self, path):
        """Digest of a directory tree: sorted relative paths with their sha256. Every file counts, dot-files,
        dot-directories and `__pycache__/` included (the compiler loads every `*.ax` of a project directory,
        whatever its name; T437a QA F1). Only a `.git` directory and Python byte-code (`*.pyc`, written by test
        generators while tests run, never read by the compiler) are skipped. A missing directory digests to
        `absent`."""
        base = Path(path)
        if not base.is_dir():
            return "absent"
        lines = []
        for dirpath, dirnames, filenames in os.walk(str(base)):
            dirnames[:] = sorted(d for d in dirnames if d not in TREE_SKIP)
            for fn in sorted(filenames):
                if fn.endswith(".pyc"):
                    continue
                fp = os.path.join(dirpath, fn)
                rel = os.path.relpath(fp, str(base)).replace("\\", "/")
                lines.append("%s\0%s\n" % (rel, self.file(fp) or "unreadable"))
        lines.sort()
        return sha256_bytes("".join(lines).encode("utf-8"))

    def dirlist(self, path):
        """Digest of the names in one directory (not recursive); a subdirectory's name carries a trailing `/`
        (T437b: a file replaced by a directory of the same name changes what a package scan loads)."""
        p = Path(path)
        if not p.is_dir():
            return "absent"
        try:
            names = []
            for n in os.listdir(str(p)):
                names.append(n + "/" if os.path.isdir(os.path.join(str(p), n)) else n)
            names.sort()
        except OSError:
            return "unreadable"
        return sha256_bytes("\n".join(names).encode("utf-8"))


# ----------------------------------------------------------------------------------------------
# Small file helpers
# ----------------------------------------------------------------------------------------------

def atomic_write_json(path, obj):
    """Write JSON atomically (temp file in the same directory + os.replace). Returns True on success."""
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    tmp = path.parent / (".tmp-%s-%s" % (os.getpid(), uuid.uuid4().hex))
    data = (json.dumps(obj, sort_keys=True, indent=0, ensure_ascii=True) + "\n").encode("utf-8")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        for attempt in range(5):
            try:
                os.replace(str(tmp), str(path))
                return True
            except PermissionError:
                time.sleep(0.05 * (attempt + 1))   # Windows: a reader holds the target open
        return False
    except OSError:
        return False
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def read_json(path):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None


DEP_ABSENT = "-"
DEP_DIR = "dir"
# A listed directory `D/ dir` is handed to the runner as the absent sentinel `D/<DIRLIST_SENTINEL>`: the runner keys
# every dependency's parent directory listing (`dirlist`), so the sentinel puts D's listing into the key, and the
# sentinel itself must stay absent. `--affected` (rule 1) treats it as "any file directly in D".
DIRLIST_SENTINEL = ".axtest-dirlist"


def parse_dep_file(path):
    """The compiler's `--dep-file` list (S2; written by `compiler/driver/opts.ax` section 10, T437b):
        `<path> <sha256>`  a file the compiler loaded (hash of the bytes it read)
        `<path> -`         a path it probed and found absent (absence fact)
        `<dir>/ dir`       a directory whose listing it used (package scan)
    Paths are relative to the compiler's working directory (the repository root for the runner) or absolute.
    Returns a list of (path, digest) in the runner's `file` digest vocabulary -- a lower-case sha256, or
    `absent` for an absence fact (the runner re-hashes a missing file to `absent`, so creating it is a miss), with
    a listed directory as its absent sentinel child (DIRLIST_SENTINEL) -- or None when the file is unreadable or
    a line is malformed."""
    try:
        with open(path, "rb") as f:
            text = f.read().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^(.*\S)\s+([0-9a-fA-F]{64}|-|dir)$", line)
        if not m:
            return None
        pth, tag = m.group(1), m.group(2)
        if tag == DEP_DIR:
            if not pth.endswith("/") or len(pth) < 2:
                return None
            out.append((pth + DIRLIST_SENTINEL, "absent"))
        elif pth.endswith("/"):
            return None
        elif tag == DEP_ABSENT:
            out.append((pth, "absent"))
        else:
            out.append((pth, tag.lower()))
    return out


def dep_matches_change(dep, changed_rel):
    """`--affected` rule 1: a changed path hits a dependency entry when it is the entry, or when the entry is a
    listed directory's sentinel and the changed path lies in that directory (at any depth: a new subdirectory
    changes the listing too)."""
    if dep == changed_rel:
        return True
    if dep.endswith("/" + DIRLIST_SENTINEL):
        d = dep[:-len(DIRLIST_SENTINEL)]
        return changed_rel.startswith(d)
    return False


# ----------------------------------------------------------------------------------------------
# Durations (per id / per mode, ms) for longest-first scheduling and the smoke bound
# ----------------------------------------------------------------------------------------------

def load_durations(cache_dir):
    d = read_json(Path(cache_dir) / "durations.json") if cache_dir else None
    if not isinstance(d, dict) or not isinstance(d.get("ids"), dict):
        return {}
    return d["ids"]


PEAKS_FILE = "peaks.json"


def load_peaks(cache_dir):
    """{id: peak MB} recorded by earlier runs (T780: peak RSS of the heaviest process of the test; the memory-token
    scheduler of axtest reserves this much while the test runs). Stored in `peaks.json` next to `durations.json`
    (a separate file: a runner older than T780 rewrites durations.json from scratch and would drop the peaks)."""
    d = read_json(Path(cache_dir) / PEAKS_FILE) if cache_dir else None
    if not isinstance(d, dict) or not isinstance(d.get("peak_mb"), dict):
        return {}
    out = {}
    for k, v in d["peak_mb"].items():
        try:
            if float(v) > 0:
                out[k] = float(v)
        except (TypeError, ValueError):
            pass
    return out


def save_peaks(cache_dir, peaks):
    """Merge {id: MB} into peaks.json: the latest measurement of an id replaces the older one (a compiler that got
    leaner must lower its reserve)."""
    if not cache_dir or not peaks:
        return
    cur = load_peaks(cache_dir)
    for tid, mb in peaks.items():
        if mb and mb > 0:
            cur[tid] = round(float(mb), 1)
    atomic_write_json(Path(cache_dir) / PEAKS_FILE, {"schema": 1, "peak_mb": cur})


def save_durations(cache_dir, updates, peaks=None):
    """Merge {id: {label: ms}} into durations.json (re-read just before the atomic write); `peaks` ({id: MB},
    T780) is forwarded to `save_peaks`."""
    if not cache_dir or not (updates or peaks):
        return
    if updates:
        cur = load_durations(cache_dir)
        for tid, labels in updates.items():
            slot = cur.setdefault(tid, {})
            for label, ms in labels.items():
                slot[label] = int(ms)
        atomic_write_json(Path(cache_dir) / "durations.json", {"schema": 1, "ids": cur})
    save_peaks(cache_dir, peaks)


def id_duration_ms(durations, tid):
    """Total recorded ms of all modes of an id, or None when unknown."""
    v = durations.get(tid)
    if not v:
        return None
    return sum(int(x) for x in v.values())


# ----------------------------------------------------------------------------------------------
# The cache
# ----------------------------------------------------------------------------------------------

class Producer:
    """Where entries of this run come from (S5)."""

    def __init__(self, root, compiler):
        self.root = Path(root)
        self.snapshot = None
        self.base = None
        self.changeset = None
        self.origin = "local"
        head = git(root, "rev-parse", "HEAD")
        if head:
            self.base = head.strip()
            self.changeset = changeset_digest(root)
        name = self.root.resolve().name
        comp_in_snapshot = any(part.startswith("build-snap-") for part in Path(compiler).resolve().parts)
        if name.startswith("build-snap-") and self.base and comp_in_snapshot:
            self.snapshot = name
            self.origin = "snapshot"
        elif name.startswith("build-snap-"):
            self.snapshot = name

    def as_dict(self):
        return {"origin": self.origin, "snapshot": self.snapshot, "base": self.base,
                "changeset": self.changeset}


def changed_paths(root):
    """Paths changed in the working tree of `root` relative to HEAD (tracked diff + untracked)."""
    out = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if out is None:
        return None
    paths = []
    parts = out.split("\0")
    i = 0
    while i < len(parts):
        rec = parts[i]
        i += 1
        if len(rec) < 4:
            continue
        st, p = rec[:2], rec[3:]
        paths.append(p)
        if st[0] in "RC":
            i += 1   # the source path of a rename/copy follows
    return sorted(set(paths))


def changeset_digest(root, hasher=None):
    hasher = hasher or Hasher()
    paths = changed_paths(root)
    if paths is None:
        return None
    lines = ["%s %s" % (p, hasher.file(Path(root) / p) or "deleted") for p in paths]
    return sha256_bytes("\n".join(lines).encode("utf-8"))


class Cache:
    """One run's view of the cache. Thread-safe for lookups and stores from the runner's worker threads."""

    def __init__(self, cache_dir, root, compiler, runner_files, read=True, write=True, gate=False,
                 max_bytes=DEFAULT_MAX_BYTES, log=None):
        self.dir = Path(cache_dir)
        self.root = Path(root).resolve()
        self.compiler = Path(compiler)
        self.read = read
        self.write = write
        self.gate = gate
        self.max_bytes = max_bytes
        self.hasher = Hasher()
        self.lock = threading.Lock()
        self.log = log or (lambda msg: None)
        self.stored = 0
        self.store_skipped = {}            # reason -> count
        self.rejected = {}                 # reason -> count (gate provenance etc.)
        self.deleted_corrupt = 0
        self._ancestor_memo = {}
        self.compiler_sha = self.hasher.file(self.compiler) or "missing"
        self.runner_sha = {}
        for f in sorted(runner_files):
            self.runner_sha[Path(f).name] = self.hasher.file(f) or "missing"
        self.producer = Producer(self.root, self.compiler)
        self.head = self.producer.base
        self.platform = platform_tag()
        self._dep_mode = None
        self._tree_memo = {}

    # -- S2 probe -------------------------------------------------------------------------------

    def dep_mode(self, compiler_cmd_fn, std_args):
        """`exact` when the compiler under test honours `--dep-file=<path>` (probed once per binary and
        recorded in probe.json by binary hash), else `superset`."""
        if self._dep_mode is not None:
            return self._dep_mode
        probe_path = self.dir / "probe.json"
        doc = read_json(probe_path) or {}
        known = doc.get(self.compiler_sha) if isinstance(doc, dict) else None
        if known in ("exact", "superset"):
            self._dep_mode = known
            return known
        mode = "superset"
        tmpdir = self.dir / ("probe-" + uuid.uuid4().hex)
        try:
            tmpdir.mkdir(parents=True, exist_ok=True)
            src = tmpdir / "probe.ax"
            src.write_bytes(b"// dep-file probe\nfn main() -> i32 {\n    0\n}\n")
            dep = tmpdir / "deps.txt"
            cmd = compiler_cmd_fn("check", "--dep-file=" + str(dep), *std_args, str(src))
            try:
                subprocess.run(cmd, cwd=str(self.root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               stdin=subprocess.DEVNULL, timeout=120)
            except (OSError, subprocess.TimeoutExpired):
                pass
            if dep.is_file() and parse_dep_file(dep) is not None:
                mode = "exact"
        except OSError:
            pass
        finally:
            for p in (tmpdir / "probe.ax", tmpdir / "deps.txt", tmpdir):
                _delete_owned(self.dir, p)
        doc = read_json(probe_path) or {}
        if not isinstance(doc, dict):
            doc = {}
        doc[self.compiler_sha] = mode
        atomic_write_json(probe_path, doc)
        self._dep_mode = mode
        return mode

    # -- key material ---------------------------------------------------------------------------

    def rel(self, p):
        return posix_rel(p, self.root)

    def abs(self, rel):
        p = Path(rel)
        return p if p.is_absolute() else self.root / p

    def ancestor_toml_deps(self, start_dir):
        deps = []
        d = Path(start_dir).resolve()
        while True:
            try:
                d.relative_to(self.root)
            except ValueError:
                break
            deps.append(["file?", self.rel(d / "axiom.toml")])
            if d == self.root:
                break
            d = d.parent
        return deps

    def dep_digest(self, kind, rel, memo=False):
        p = self.abs(rel)
        if kind == "tree":
            if memo:
                # before the run (lookup/prepare phase) a tree is walked once per run; the after-run check of
                # S2 always walks again (memo=False)
                with self.lock:
                    got = self._tree_memo.get(str(p))
                if got is None:
                    got = self.hasher.tree(p)
                    with self.lock:
                        self._tree_memo[str(p)] = got
                return got
            return self.hasher.tree(p)
        if kind == "dirlist":
            return self.hasher.dirlist(p)
        if kind in ("file", "file?"):
            return self.hasher.file(p) or "absent"
        return "unknown-kind"

    def with_digests(self, deps, memo=False):
        """[[kind, rel], ...] -> sorted unique [[kind, rel, digest], ...]."""
        uniq = sorted({(k, r) for k, r in deps})
        return [[k, r, self.dep_digest(k, r, memo)] for k, r in uniq]

    @staticmethod
    def full_key(prekey, deps_with_digests):
        return sha256_bytes(canonical({"prekey": prekey, "deps": deps_with_digests}).encode("utf-8"))

    # -- lookup ---------------------------------------------------------------------------------

    def _entry_dir(self, prekey):
        return self.dir / "entries" / prekey[:2] / prekey

    def _record_sha(self, rec):
        body = {k: v for k, v in rec.items() if k != "record_sha256"}
        return sha256_bytes(canonical(body).encode("utf-8"))

    def is_ancestor(self, base):
        if not base or not self.head:
            return False
        if base == self.head:
            return True
        with self.lock:
            if base in self._ancestor_memo:
                return self._ancestor_memo[base]
        try:
            r = subprocess.run(["git", "merge-base", "--is-ancestor", base, self.head], cwd=str(self.root),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            ok = r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        with self.lock:
            self._ancestor_memo[base] = ok
        return ok

    def _reject(self, reason):
        with self.lock:
            self.rejected[reason] = self.rejected.get(reason, 0) + 1

    def lookup(self, prekey, pre):
        """The valid record for `prekey`, or None. Corrupt files are deleted."""
        if not self.read:
            return None
        d = self._entry_dir(prekey)
        try:
            files = [d / n for n in os.listdir(str(d)) if n.endswith(".json") and not n.startswith(".")]
        except OSError:
            return None
        try:
            files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            pass
        for f in files[:MAX_CANDIDATES]:
            rec = read_json(f)
            if rec is None and not os.path.lexists(str(f)):
                continue        # removed by another run since the listing: a plain miss
            ok = (isinstance(rec, dict) and rec.get("schema") == SCHEMA and rec.get("prekey") == prekey
                  and isinstance(rec.get("deps"), list) and isinstance(rec.get("results"), dict)
                  and rec.get("record_sha256") == self._record_sha(rec)
                  and f.stem == rec.get("key") and rec.get("pre") == pre)
            if ok:
                for r in rec["results"].values():
                    if not isinstance(r, dict) or r.get("state") != "PASS":
                        ok = False
            if not ok:
                self._delete(f)
                with self.lock:
                    self.deleted_corrupt += 1
                continue
            try:
                deps = [[str(k), str(r)] for k, r, _d in rec["deps"]]
            except (TypeError, ValueError):
                self._delete(f)
                continue
            if self.full_key(prekey, self.with_digests(deps, memo=True)) != rec["key"]:
                continue        # inputs changed since; not corrupt
            if self.gate:
                prod = rec.get("producer") or {}
                if prod.get("origin") != "snapshot":
                    self._reject("origin-local")
                    continue
                if not self.is_ancestor(prod.get("base")):
                    self._reject("base-not-ancestor")
                    continue
            try:
                os.utime(str(f), None)          # LRU: a hit is a use
            except OSError:
                pass
            return rec
        return None

    def _delete(self, f):
        _delete_owned(self.dir, f)

    def delete_record(self, rec):
        if rec and rec.get("prekey") and rec.get("key"):
            self._delete(self._entry_dir(rec["prekey"]) / (rec["key"] + ".json"))

    # -- store ----------------------------------------------------------------------------------

    def skip_store(self, reason):
        with self.lock:
            self.store_skipped[reason] = self.store_skipped.get(reason, 0) + 1

    def store(self, test_id, prekey, pre, deps_before, deps_after, results, dep_source, exact_paths=None):
        """Store a PASS record (S3) if the dependency digests did not change during the run (S2)."""
        if not self.write:
            return False
        if deps_before != deps_after:
            self.skip_store("inputs changed during the run")
            return False
        for r in results.values():
            if r.get("state") != "PASS":
                self.skip_store("not PASS")
                return False
        key = self.full_key(prekey, deps_after)
        rec = {
            "schema": SCHEMA,
            "key": key,
            "prekey": prekey,
            "pre": pre,
            "test": test_id,
            "deps": deps_after,
            "dep_source": dep_source,
            "results": results,
            "producer": self.producer.as_dict(),
            "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        rec["record_sha256"] = self._record_sha(rec)
        ok = atomic_write_json(self._entry_dir(prekey) / (key + ".json"), rec)
        if ok:
            with self.lock:
                self.stored += 1
            if dep_source == "exact" and exact_paths is not None:
                hid = sha256_bytes(test_id.encode("utf-8"))
                atomic_write_json(self.dir / "deps-index" / hid[:2] / (hid + ".json"),
                                  {"id": test_id, "deps": sorted(set(exact_paths)),
                                   "compiler": self.compiler_sha, "created": rec["created"]})
        return ok

    # -- size limit (S7, T799c) -----------------------------------------------------------------

    def maintain(self):
        """The share of the size maintenance that this run owes for what it stored. Returns entries removed."""
        if not self.stored:
            return 0
        return maintain(self.dir, self.max_bytes, self.stored,
                        MAINTAIN_SECONDS + MAINTAIN_SECONDS_PER_STORE * self.stored)


# ----------------------------------------------------------------------------------------------
# Size maintenance (S7, T799c): a few units of entries/ per run, never the whole tree
# ----------------------------------------------------------------------------------------------

GC_STATE = "gc.json"
GC_LOCK = "gc.lock"
HEX = "0123456789abcdef"


def unit_depth(max_bytes):
    """Number of leading prekey digits that make a unit (0: the whole tree is one unit)."""
    for depth in (3, 2):
        if max_bytes >> (4 * depth) >= UNIT_MIN_BYTES:
            return depth
    return 0


class _Lock:
    """An OS file lock, so that a killed run never leaves it held. `ok` is False when another run holds it."""

    def __init__(self, path):
        self.ok = False
        self.f = None
        try:
            self.f = open(path, "a+b")
            self.f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.ok = True
        except OSError:
            pass

    def close(self):
        if self.f is not None:
            self.f.close()          # releases the lock
            self.f = None


def _listdir(path):
    try:
        return os.listdir(path)
    except OSError:
        return []


HEX2_RE = re.compile(r"[0-9a-f]{2}")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
TMP_RE = re.compile(r"\.tmp-[0-9]+-[0-9a-f]{32}")             # atomic_write_json
PROBE_RE = re.compile(r"probe-[0-9a-f]{32}")                   # Cache.dep_mode
REPARSE_POINT = 0x400                                          # Windows: junctions, symbolic links


def _layout(parts):
    """What the cache itself creates at this place below its directory: "file", "dir" or None (foreign)."""
    top, n = parts[0], len(parts)
    if PROBE_RE.fullmatch(top):
        return "dir" if n == 1 else "file" if n == 2 and parts[1] in ("probe.ax", "deps.txt") else None
    if n == 1:
        return "dir" if top in ("entries", "deps-index") else "file" if top == GC_STATE else None
    if top not in ("entries", "deps-index") or not HEX2_RE.fullmatch(parts[1]):
        return None
    if n == 2:
        return "dir"
    depth = 4 if top == "entries" else 3                       # entries/ has the key folder in between
    hashed = parts[2]
    if top == "entries" or not TMP_RE.fullmatch(hashed):
        stem = hashed if top == "entries" else hashed[:-5] if hashed.endswith(".json") else ""
        if not HEX64_RE.fullmatch(stem) or not stem.startswith(parts[1]):
            return None
    if n == 3:
        return "dir" if top == "entries" else "file"
    if n != depth:
        return None
    name = parts[3]
    ok = TMP_RE.fullmatch(name) or (name.endswith(".json") and HEX64_RE.fullmatch(name[:-5]))
    return "file" if ok else None


def _is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE_POINT)


def _owned(cache_dir, path):
    """"file" or "dir" when `path` is something the cache may delete: it has the cache's layout, is of that
    type, and no part of it below the cache directory is a link or a junction. None otherwise."""
    try:
        parts = os.path.relpath(str(path), str(cache_dir)).replace("\\", "/").split("/")
    except ValueError:                                         # another drive
        return None
    kind = _layout(parts)
    if kind is None:
        return None
    p = str(cache_dir)
    for i, name in enumerate(parts):
        p = os.path.join(p, name)
        try:
            st = os.lstat(p)
        except OSError:
            return None
        want_dir = i + 1 < len(parts) or kind == "dir"
        if _is_link(st) or not (stat.S_ISDIR if want_dir else stat.S_ISREG)(st.st_mode):
            return None
    return kind


def _delete_owned(cache_dir, path):
    """The only way this module deletes below a cache directory. True when `path` was removed."""
    kind = _owned(cache_dir, path)
    if kind is None:
        return False
    try:
        (os.rmdir if kind == "dir" else os.remove)(str(path))  # rmdir: an empty directory only
        return True
    except OSError:
        return False


def _unit_dirs(base, depth, unit, shard_names):
    """The prekey directories of one unit."""
    if depth == 0:
        return [os.path.join(base, x, n) for x in _listdir(base) if HEX2_RE.fullmatch(x)
                for n in _listdir(os.path.join(base, x))]
    prefix = "%0*x" % (depth, unit)
    xx = prefix[:2]
    names = shard_names.get(xx)
    if names is None:
        names = shard_names[xx] = _listdir(os.path.join(base, xx))
    return [os.path.join(base, xx, n) for n in names if n.startswith(prefix)]


def _prune_unit(cache_dir, dirs, share):
    """Cut the entries under `dirs` down to UNIT_KEEP * share when they exceed `share` bytes, longest unused
    first; the newest one stays whatever its size (it may have been stored just now), unless the share is 0.
    Foreign files are neither counted nor touched. Returns (entries looked at, entries removed). Every error is
    another run at work: skip the file."""
    files = []
    total = 0
    now = time.time()
    for d in dirs:
        if _owned(cache_dir, d) != "dir":
            continue
        try:
            with os.scandir(d) as it:
                found = list(it)
        except OSError:
            continue
        if not found:
            # an empty prekey directory costs a read at every visit; a young one may be about to be written
            try:
                if now - os.stat(d).st_mtime > STALE_SECONDS:
                    _delete_owned(cache_dir, d)
            except OSError:
                pass
            continue
        for e in found:
            tmp = bool(TMP_RE.fullmatch(e.name))
            if not (tmp or (e.name.endswith(".json") and HEX64_RE.fullmatch(e.name[:-5]))):
                continue
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if _is_link(st) or not stat.S_ISREG(st.st_mode):
                continue
            if tmp:
                if now - st.st_mtime > STALE_SECONDS:
                    _delete_owned(cache_dir, e.path)
                continue
            files.append((st.st_mtime, st.st_size, e.path))
            total += st.st_size
    looked = len(files)
    removed = 0
    if total > share:
        files.sort()
        target = int(share * UNIT_KEEP)
        for _mt, size, p in (files[:-1] if share > 0 else files):
            if total <= target:
                break
            if _delete_owned(cache_dir, p):
                removed += 1
            total -= size
    return looked, removed


def maintain(cache_dir, max_bytes, stored, seconds):
    """Visit the units after the recorded position until UNIT_SHARE * `stored` entries (plus what earlier runs
    could not finish in their time) were looked at or `seconds` passed; at least one unit. Does nothing while
    another run is at it. Returns the number of entries removed."""
    cache_dir = Path(cache_dir)
    base = str(cache_dir / "entries")
    if _owned(cache_dir, base) != "dir":
        return 0
    lock = _Lock(str(cache_dir / GC_LOCK))
    if not lock.ok:
        lock.close()
        return 0
    try:
        depth = unit_depth(max_bytes)
        units = 16 ** depth
        share = max_bytes // units
        try:
            state = read_json(cache_dir / GC_STATE)
        except Exception:          # any unreadable state (RecursionError included) counts as missing
            state = None
        state = state if isinstance(state, dict) else {}
        unit = state.get("next")
        if not isinstance(unit, int) or state.get("units") != units or not 0 <= unit < units:
            unit = random.randrange(units)      # no usable position: any start reaches every unit
        owed = state.get("owed")
        owed = owed if isinstance(owed, int) and owed > 0 else 0
        owed += UNIT_SHARE * stored
        deadline = time.monotonic() + seconds
        removed = 0
        shard_names = {}
        written = time.monotonic()
        for visited in range(1, units + 1):
            looked, gone = _prune_unit(cache_dir, _unit_dirs(base, depth, unit, shard_names), share)
            removed += gone
            owed -= looked
            unit = (unit + 1) % units
            done = owed <= 0 or visited == units or time.monotonic() >= deadline
            if done or time.monotonic() - written >= 0.5:    # a killed run goes on near where it was
                written = time.monotonic()
                atomic_write_json(cache_dir / GC_STATE, {"units": units, "next": unit,
                                                         "owed": 0 if visited == units else max(0, owed)})
            if done:
                break
        return removed
    finally:
        lock.close()


def _walk(cache_dir, top, errors):
    """(path, "file" / "dir" / None) of everything below `top`, children first. Only directories of the cache's
    own layout are entered, so links, junctions and foreign folders are listed, never followed."""
    try:
        with os.scandir(str(top)) as it:
            children = sorted(e.path for e in it)
    except OSError:
        errors.append(str(top))
        return
    for p in children:
        kind = _owned(cache_dir, p)
        if kind is None and not os.path.lexists(p):
            continue                                           # removed by another run meanwhile
        if kind == "dir":
            yield from _walk(cache_dir, p, errors)
        yield p, kind


def cache_size(cache_dir):
    """(entries, bytes) of entries/ -- a full walk, for the `size` command only."""
    count = total = 0
    base = Path(cache_dir) / "entries"
    if _owned(cache_dir, base) == "dir":
        for p, kind in _walk(cache_dir, base, []):
            if kind == "file" and p.endswith(".json"):
                try:
                    total += os.stat(p).st_size
                    count += 1
                except OSError:
                    pass
    return count, total


def looks_like_cache(cache_dir):
    """True when a runner has used this directory: its probe.json or gc.json, or an entry folder."""
    d = Path(cache_dir)
    try:
        probe = read_json(d / "probe.json")
        if isinstance(probe, dict) and probe and all(v in ("exact", "superset") for v in probe.values()):
            return True
        state = read_json(d / GC_STATE)
        if isinstance(state, dict) and "units" in state and "next" in state:
            return True
    except Exception:
        pass
    base = str(d / "entries")
    return any(_owned(d, os.path.join(base, x, n)) == "dir"
               for x in _listdir(base) for n in _listdir(os.path.join(base, x)))


def clear(cache_dir):
    """Delete the entries and the dependency index, file by file. Returns (foreign paths left, failed paths)."""
    d = Path(cache_dir)
    left, failed = [], []

    def drop(path, kind):
        if _delete_owned(d, path) or not os.path.lexists(str(path)):
            return
        if kind == "file" or not _listdir(str(path)):          # a directory that still holds something stays
            failed.append(os.path.relpath(str(path), str(d)).replace("\\", "/"))

    for name in ("entries", "deps-index", GC_STATE):           # durations and peaks only order and pace runs
        top = d / name
        if not os.path.lexists(str(top)):
            continue
        kind = _owned(d, top)
        if kind is None:
            left.append(name)
            continue
        if kind == "dir":
            for p, k in _walk(d, top, failed):
                if k is None:
                    left.append(os.path.relpath(p, str(d)).replace("\\", "/"))
                else:
                    drop(p, k)
        drop(top, kind)
    return left, failed


def _some(names):
    return ", ".join(names[:5]) + (" (and %d more)" % (len(names) - 5) if len(names) > 5 else "")


def prune_all(cache_dir, max_bytes):
    """Every unit once (the `prune` command). Returns entries removed, or None while another run holds the lock."""
    cache_dir = Path(cache_dir)
    base = str(cache_dir / "entries")
    lock = _Lock(str(cache_dir / GC_LOCK)) if _owned(cache_dir, base) == "dir" else None
    if lock is None:
        return 0
    try:
        if not lock.ok:
            return None
        depth = unit_depth(max_bytes)
        shard_names = {}
        return sum(_prune_unit(cache_dir, _unit_dirs(base, depth, u, shard_names), max_bytes >> (4 * depth))[1]
                   for u in range(16 ** depth))
    finally:
        lock.close()


def command(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="axtest_cache.py", description="Show, prune or empty the test result cache.")
    ap.add_argument("action", choices=("size", "prune", "clear"))
    ap.add_argument("--cache-dir", default=None, metavar="DIR")
    ap.add_argument("--cache-max-mb", type=int, default=DEFAULT_MAX_BYTES >> 20, metavar="MB")
    opts = ap.parse_args(argv)
    if opts.cache_dir is not None and not opts.cache_dir.strip():
        ap.error("--cache-dir is empty")
    if opts.cache_max_mb < 0:
        ap.error("--cache-max-mb must be >= 0")
    try:
        sys.stdout.reconfigure(errors="backslashreplace")      # foreign file names may be anything
    except AttributeError:
        pass
    d = Path(opts.cache_dir) if opts.cache_dir else default_cache_dir(Path(__file__).resolve().parent.parent)
    if opts.action != "size" and not looks_like_cache(d):
        print("axtest_cache.py: %s does not look like a result cache; nothing was changed" % d.as_posix(),
              file=sys.stderr)
        return 2
    status = 0
    if opts.action == "clear":
        left, failed = clear(d)
        if left:
            print("left alone, not part of the cache: %s" % _some(left))
        if failed:
            print("axtest_cache.py: could not delete: %s" % _some(failed), file=sys.stderr)
            status = 1
    elif opts.action == "prune":
        removed = prune_all(d, opts.cache_max_mb << 20)
        if removed is None:
            print("another run is pruning %s" % d.as_posix())
            return 1
        print("removed %d entries" % removed)
    count, total = cache_size(d)
    print("%s: %d entries, %.1f MiB (limit %d MiB)" % (d.as_posix(), count, total / (1 << 20), opts.cache_max_mb))
    return status


def load_exact_deps_index(cache_dir):
    """{test id: [dep paths]} from deps-index/ (newest exact dependency list per id)."""
    out = {}
    base = Path(cache_dir) / "deps-index"
    if not base.is_dir():
        return out
    for dirpath, _dirs, names in os.walk(str(base)):
        for n in names:
            if not n.endswith(".json") or n.startswith("."):
                continue
            doc = read_json(os.path.join(dirpath, n))
            if isinstance(doc, dict) and isinstance(doc.get("id"), str) and isinstance(doc.get("deps"), list):
                out[doc["id"]] = [str(x) for x in doc["deps"]]
    return out


# ----------------------------------------------------------------------------------------------
# S4 helpers (superset mode): a conservative nondeterminism filter over the test's own sources plus the
# std modules they reference (transitively, textually)
# ----------------------------------------------------------------------------------------------

class StdIndex:
    def __init__(self, std_root):
        self.std_root = Path(std_root) if std_root else None
        self._refs = {}
        self._lock = threading.Lock()

    def module_files(self, modpath):
        """Files that may hold std module `std.a.b` or one of its prefixes (items: `std.a.b.Item`)."""
        if self.std_root is None:
            return []
        parts = modpath.split(".")[1:]
        out = []
        while parts:
            base = self.std_root.joinpath(*parts)
            for cand in (base.with_suffix(".ax"), base / "mod.ax"):
                if cand.is_file():
                    out.append(cand)
            if base.is_dir():
                out.append(base)          # a directory module: all its files
            if out:
                return out
            parts = parts[:-1]
        return out

    def refs_of(self, path):
        p = str(path)
        with self._lock:
            if p in self._refs:
                return self._refs[p]
        found = set()
        files = [Path(p)] if os.path.isfile(p) else (sorted(Path(p).rglob("*.ax")) if os.path.isdir(p) else [])
        for f in files:
            try:
                text = f.read_bytes().decode("utf-8", "replace")
            except OSError:
                continue
            found.update(STD_REF_RE.findall(text))
        res = sorted(found)
        with self._lock:
            self._refs[p] = res
        return res

    def binding_names(self):
        """Every nondeterministic leaf binding declared anywhere under the std root (deny by default: a leaf
        binding not in DETERMINISTIC_BINDINGS), as written (`Sleep`, `monotonic_ns`, `__ax_host_thread_spawn`)."""
        with self._lock:
            cached = getattr(self, "_bindings", None)
        if cached is not None:
            return cached
        names = set()
        if self.std_root is not None and self.std_root.is_dir():
            for f in sorted(self.std_root.rglob("*.ax")):
                try:
                    text = f.read_bytes().decode("utf-8", "replace")
                except OSError:
                    continue
                for n in leaf_bindings(text):
                    if not binding_is_deterministic(n):
                        names.add(n)
        res = frozenset(names)
        with self._lock:
            self._bindings = res
        return res

    def _name_rx(self):
        names = self.binding_names()
        if not names:
            return None
        rx = getattr(self, "_name_rx_c", None)
        if rx is None:
            rx = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(n) for n in sorted(names, key=len,
                                                                                            reverse=True))
                            + r")(?![A-Za-z0-9_])")
            self._name_rx_c = rx
        return rx

    def text_uses_binding(self, text):
        """The nondeterministic leaf binding a source text *uses* -- mentions other than in its own `fn NAME`
        declaration (call, `use`/`pub use` re-export, alias, function value) -- or a mention of a host provider
        `__ax_host_<name>` of a nondeterministic intrinsic; None otherwise."""
        code = strip_comments(text)
        rx = self._name_rx()
        if rx is not None:
            for m in rx.finditer(code):
                before = code[max(0, m.start() - 40):m.start()]
                if re.search(r"\bfn\s+$", before):
                    continue                       # its own declaration
                return m.group(1)
        for m in HOST_NAME_RE.finditer(code):
            if not binding_is_deterministic(m.group(1)):
                before = code[max(0, m.start() - 40):m.start()]
                if not re.search(r"\bfn\s+$", before):
                    return HOST_PROVIDER_PREFIX + m.group(1)
        return None

    def file_calls_binding(self, path):
        """The nondeterministic leaf binding a std file (or directory module) uses, or None (memoised)."""
        p = str(path)
        with self._lock:
            memo = self.__dict__.setdefault("_calls", {})
            if p in memo:
                return memo[p]
        found = None
        files = [Path(p)] if os.path.isfile(p) else (sorted(Path(p).rglob("*.ax")) if os.path.isdir(p) else [])
        for f in files:
            try:
                found = self.text_uses_binding(f.read_bytes().decode("utf-8", "replace"))
            except OSError:
                continue
            if found:
                break
        with self._lock:
            memo[p] = found
        return found

    def source_binding(self, text):
        """A nondeterministic leaf binding the test source declares (FFI / `@intrinsic` / host provider not on
        the deterministic list), uses (one declared in std) or imports."""
        for n, kind in sorted(leaf_bindings(text).items()):
            if not binding_is_deterministic(n):
                return "declares %s binding `%s` (not classified deterministic)" % (kind, n)
        u = self.text_uses_binding(text)
        if u:
            return "uses host binding `%s`" % u
        for n in USE_LAST_RE.findall(strip_comments(text)):
            if nondet_name(n):
                return "imports `%s`" % n
        return None

    def nondet_reason(self, source_texts):
        """A reason string when the sources (or the std modules they reach) involve threads, sync, async,
        time, or an OS timer/clock/environment/randomness/process-id binding; None otherwise."""
        todo = []
        for text in source_texts:
            m = NONDET_SOURCE_RE.search(text)
            if m:
                return "source mentions `%s`" % m.group(0)
            b = self.source_binding(text)
            if b:
                return b
            todo.extend(STD_REF_RE.findall(text))
        seen_files = set()
        # G2: the implicitly loaded std files are reached by every program, with or without `std.` text
        if self.std_root is not None:
            for rel in IMPLICIT_STD_FILES:
                f = self.std_root.joinpath(*rel.split("/"))
                if not f.is_file():
                    continue
                seen_files.add(str(f))
                b = self.file_calls_binding(f)
                if b:
                    return "implicitly loaded std/%s uses host binding `%s`" % (rel, b)
                todo.extend(self.refs_of(f))
        seen_mods = set()
        while todo:
            mod = todo.pop()
            if mod in seen_mods:
                continue
            seen_mods.add(mod)
            parts = mod.split(".")
            if len(parts) > 1 and parts[1] in NONDET_STD_DIRS:
                return "reaches std.%s" % parts[1]
            for f in self.module_files(mod):
                key = str(f)
                if key in seen_files:
                    continue
                seen_files.add(key)
                if self.std_root is not None:
                    try:
                        relparts = Path(f).resolve().relative_to(self.std_root.resolve()).parts
                    except ValueError:
                        relparts = ()
                    if relparts and relparts[0] in NONDET_STD_DIRS:
                        return "reaches std/%s" % relparts[0]
                b = self.file_calls_binding(f)
                if b:
                    return "reaches %s, which calls host binding `%s`" % (Path(f).name, b)
                todo.extend(self.refs_of(f))
        return None


def exact_deps_nondet(dep_rels, std_rel, std_index=None, root=None):
    """S4 for an exact dependency list: a dependency under std/{thread,sync,async,time}, or (with std_index and
    root) a loaded std file that uses a nondeterministic leaf binding (OS thread/timer/env/... bindings). The
    list holds every loaded file, the implicitly loaded prelude/core/future files included (G2)."""
    prefix = (std_rel.rstrip("/") + "/") if std_rel else "std/"
    for r in dep_rels:
        if r.startswith(prefix):
            first = r[len(prefix):].split("/", 1)[0]
            if first in NONDET_STD_DIRS:
                return "depends on %s%s" % (prefix, first)
            if std_index is not None and root is not None and r.endswith(".ax"):
                b = std_index.file_calls_binding(Path(root) / r)
                if b:
                    return "depends on %s, which uses host binding `%s`" % (r, b)
    return None


if __name__ == "__main__":
    sys.exit(command(sys.argv[1:]))
