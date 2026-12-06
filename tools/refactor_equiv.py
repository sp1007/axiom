#!/usr/bin/env python3
"""refactor_equiv - behavioural equivalence checker for compiler refactors (T499h; ADR-0054 D3).

Given two `axiomc` binaries (`--before` and `--after`), compiles a fixed corpus -- every `run` and
`diff` test input under `tests/run/**` and `tests/diff/**` -- with both compilers under a
deterministic environment (`SOURCE_DATE_EPOCH=0`), and compares:

  1. `--emit=mir` dump (`<compiler> inspect --emit=mir [--std-root <std>] [flags...] <input>`)
  2. Native `.exe` bytes (`<compiler> build [--std-root <std>] [flags...] -o <out.exe> <input>`)

Prints the first differing file (in deterministic sorted corpus order) and exits non-zero (1) on
any difference; exits 0 when every file in the corpus matches byte-for-byte; exits 2 on usage or
configuration error.

Options:
  --before PATH        Path to the baseline (before) axiomc executable (or .py stub for tests).
  --after PATH         Path to the refactored (after) axiomc executable (or .py stub for tests).
  --jobs N, -j N       Parallel worker threads (default: 2).
  --sample K           Run a deterministic random subset of K files (for quick iteration).
  --seed S             PRNG seed for --sample (default: 0).
  --root DIR           Repository root containing tests/ and std/ (default: parent of tools/).
  --std-root DIR       Standard library root passed via --std-root (default: <root>/std if present).
  --corpus DIR         Corpus subdirectory relative to --root (repeatable; default: tests/run, tests/diff).
  --timeout SEC        Per-compile timeout in seconds (default: 60.0).
  -v, --verbose        Print per-file status.

Python 3 standard library only.
"""

import argparse
import concurrent.futures
import hashlib
import os
import random
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKIP_DIRS = {"fixtures", "__pycache__"}
HEADER_DIRECTIVE_RE = re.compile(r"^//[ \t]*([a-z][a-z0-9-]*):[ \t]?(.*)$")
MANIFEST_DIRECTIVE_RE = re.compile(r"^([a-z][a-z0-9-]*):[ \t]?(.*)$")
TYPE_ID_RE = re.compile(rb"type#\d+")
DEFAULT_CORPUS = ("tests/run", "tests/diff")


class CorpusEntry(object):
    """One compilable input discovered from the test corpus."""

    __slots__ = ("rel_id", "input_path", "flags", "check_native")

    def __init__(self, rel_id, input_path, flags, check_native):
        self.rel_id = rel_id
        self.input_path = input_path
        self.flags = list(flags)
        self.check_native = bool(check_native)


class DiffResult(object):
    """Comparison outcome for a single CorpusEntry."""

    __slots__ = ("rel_id", "ok", "stage", "detail", "mir_checked", "exe_checked", "both_failed", "mir_nondet_typeid")

    def __init__(
        self,
        rel_id,
        ok,
        stage="",
        detail="",
        mir_checked=False,
        exe_checked=False,
        both_failed=False,
        mir_nondet_typeid=False,
    ):
        self.rel_id = rel_id
        self.ok = ok
        self.stage = stage
        self.detail = detail
        self.mir_checked = mir_checked
        self.exe_checked = exe_checked
        self.both_failed = both_failed
        self.mir_nondet_typeid = mir_nondet_typeid


def _parse_header_directives(path, is_manifest):
    """Read directive key->list[str] from a .ax header or .test manifest."""
    dirs = {}
    rx = MANIFEST_DIRECTIVE_RE if is_manifest else HEADER_DIRECTIVE_RE
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.rstrip("\r\n")
                if not is_manifest:
                    if not line.startswith("//"):
                        if line.strip() == "":
                            continue
                        break
                else:
                    s = line.strip()
                    if not s or s.startswith("#"):
                        continue
                m = rx.match(line)
                if m:
                    dirs.setdefault(m.group(1), []).append(m.group(2).strip())
    except OSError:
        return {}
    return dirs


def _extract_flags(dirs):
    flags = []
    for raw in dirs.get("flags", []):
        try:
            flags.extend(shlex.split(raw))
        except ValueError:
            pass
    return flags


def _wants_native(dirs):
    modes_raw = dirs.get("modes", [])
    if not modes_raw:
        return True
    modes = modes_raw[-1].split()
    return "native" in modes


def discover_corpus(root, corpus_dirs=DEFAULT_CORPUS):
    """Discover all `run` and `diff` test inputs under `corpus_dirs`, sorted by rel_id."""
    root = Path(root).resolve()
    entries = []
    seen_ids = set()

    for rel_sub in corpus_dirs:
        base = (root / rel_sub).resolve()
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(str(base)):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
            dp = Path(dirpath)
            filenames = sorted(filenames)

            # Check for manifest (.test) files first
            manifest_inputs = set()
            for fn in filenames:
                if not fn.endswith(".test"):
                    continue
                p = dp / fn
                dirs = _parse_header_directives(p, is_manifest=True)
                kind_list = dirs.get("test", [])
                kind = kind_list[-1] if kind_list else None
                if kind not in ("run", "diff"):
                    continue
                if dirs.get("xfail"):
                    continue
                if any(r == "axiom0-internal" for r in dirs.get("requires", [])):
                    continue
                inp_list = dirs.get("input", [])
                if inp_list:
                    inp = (dp / inp_list[-1]).resolve()
                elif (dp / "axiom.toml").is_file():
                    inp = dp.resolve()
                else:
                    stem_ax = dp / (p.stem + ".ax")
                    if stem_ax.is_file():
                        inp = stem_ax.resolve()
                    else:
                        continue
                if not inp.exists():
                    continue
                manifest_inputs.add(inp)
                rel_id = p.relative_to(root).as_posix()
                if rel_id not in seen_ids:
                    seen_ids.add(rel_id)
                    entries.append(CorpusEntry(rel_id, inp, _extract_flags(dirs), _wants_native(dirs)))

            # Check standalone .ax test files
            for fn in filenames:
                if not fn.endswith(".ax"):
                    continue
                p = (dp / fn).resolve()
                if p in manifest_inputs:
                    continue
                dirs = _parse_header_directives(p, is_manifest=False)
                kind_list = dirs.get("test", [])
                kind = kind_list[-1] if kind_list else None
                if kind not in ("run", "diff"):
                    continue
                if dirs.get("xfail"):
                    continue
                if any(r == "axiom0-internal" for r in dirs.get("requires", [])):
                    continue
                rel_id = p.relative_to(root).as_posix()
                if rel_id not in seen_ids:
                    seen_ids.add(rel_id)
                    entries.append(CorpusEntry(rel_id, p, _extract_flags(dirs), _wants_native(dirs)))

    entries.sort(key=lambda e: e.rel_id)
    return entries


def select_sample(entries, sample_k, seed):
    """Return a deterministic subset of size `sample_k` (sorted by rel_id) using `seed`."""
    if sample_k is None or sample_k >= len(entries):
        return list(entries)
    if sample_k <= 0:
        return []
    rng = random.Random(seed)
    chosen = rng.sample(entries, sample_k)
    chosen.sort(key=lambda e: e.rel_id)
    return chosen


def _compiler_cmd(compiler_path):
    p = str(compiler_path)
    if p.lower().endswith(".py"):
        return [sys.executable, p]
    return [p]


def _clean_env():
    env = dict(os.environ)
    env["SOURCE_DATE_EPOCH"] = "0"
    env.pop("AXIOM_STD", None)
    return env


def _run_cmd(cmd, cwd, env, timeout):
    try:
        p = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        return p.returncode, p.stdout, p.stderr, None
    except subprocess.TimeoutExpired:
        return -1, b"", b"", "timeout after %.1fs" % timeout
    except OSError as e:
        return -1, b"", b"", "spawn error: %s" % e


def _sha256_hex(data):
    return hashlib.sha256(data).hexdigest()[:16]


def _first_byte_diff(a, b):
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return "first byte diff at offset %d (before=0x%02x after=0x%02x; len %d vs %d)" % (
                i, a[i], b[i], len(a), len(b)
            )
    if len(a) != len(b):
        return "length differs (%d vs %d bytes)" % (len(a), len(b))
    return "equal"


def _first_line_diff(a, b):
    la = a.splitlines()
    lb = b.splitlines()
    n = min(len(la), len(lb))
    for i in range(n):
        if la[i] != lb[i]:
            sa = la[i].decode("utf-8", "replace")[:120]
            sb = lb[i].decode("utf-8", "replace")[:120]
            return "line %d differs:\n  before: %s\n  after:  %s" % (i + 1, sa, sb)
    if len(la) != len(lb):
        return "line count differs (%d vs %d)" % (len(la), len(lb))
    return _first_byte_diff(a, b)


def _normalize_output_path_in_bytes(data, tmp_path):
    """Strip incidental temp path differences if a compiler mentions the -o path on stderr."""
    if not tmp_path:
        return data
    b = str(tmp_path).encode("utf-8", "replace")
    return data.replace(b, b"<OUT>").replace(b.replace(b"\\", b"/"), b"<OUT>")


def compare_entry(entry, before_bin, after_bin, root, std_root, timeout):
    """Compare MIR dump and native .exe bytes for one CorpusEntry."""
    env = _clean_env()
    std_args = ["--std-root", str(std_root)] if std_root else []
    try:
        inp_arg = entry.input_path.relative_to(root).as_posix()
    except ValueError:
        inp_arg = str(entry.input_path)

    # 1. Compare --emit=mir
    mir_before_cmd = _compiler_cmd(before_bin) + ["inspect", "--emit=mir"] + std_args + entry.flags + [inp_arg]
    mir_after_cmd = _compiler_cmd(after_bin) + ["inspect", "--emit=mir"] + std_args + entry.flags + [inp_arg]

    rc_b, out_b, err_b, exc_b = _run_cmd(mir_before_cmd, root, env, timeout)
    if exc_b is not None:
        return DiffResult(entry.rel_id, False, stage="mir", detail="before failed: %s" % exc_b)
    rc_a, out_a, err_a, exc_a = _run_cmd(mir_after_cmd, root, env, timeout)
    if exc_a is not None:
        return DiffResult(entry.rel_id, False, stage="mir", detail="after failed: %s" % exc_a)

    if rc_b != rc_a:
        return DiffResult(
            entry.rel_id, False, stage="mir",
            detail="exit code mismatch (before=%d after=%d)" % (rc_b, rc_a),
        )
    mir_nondet_typeid = False
    if out_b != out_a:
        # Verify whether the baseline compiler itself is non-deterministic in `type#N` numbering
        # (e.g. ASLR pointer-hashed map iteration during async lowering). Only if `out_b` and `out_a`
        # are already identical after normalizing `type#\d+` AND re-running `before` (up to 4 times)
        # reproduces non-determinism in `before` itself do we accept the normalized MIR, while
        # still running the strict byte-for-byte native `.exe` check below.
        norm_b = TYPE_ID_RE.sub(b"type#?", out_b)
        norm_a = TYPE_ID_RE.sub(b"type#?", out_a)
        baseline_nondet = False
        if norm_b == norm_a:
            for _ in range(4):
                rc_b2, out_b2, _, exc_b2 = _run_cmd(mir_before_cmd, root, env, timeout)
                if exc_b2 is None and rc_b2 == rc_b and out_b2 != out_b and TYPE_ID_RE.sub(b"type#?", out_b2) == norm_b:
                    baseline_nondet = True
                    break
        if baseline_nondet:
            mir_nondet_typeid = True
        else:
            return DiffResult(
                entry.rel_id, False, stage="mir",
                detail="MIR stdout mismatch (before sha=%s after sha=%s): %s" % (
                    _sha256_hex(out_b), _sha256_hex(out_a), _first_line_diff(out_b, out_a)
                ),
            )
    if err_b != err_a:
        return DiffResult(
            entry.rel_id, False, stage="mir",
            detail="MIR stderr mismatch (before sha=%s after sha=%s): %s" % (
                _sha256_hex(err_b), _sha256_hex(err_a), _first_line_diff(err_b, err_a)
            ),
        )

    mir_checked = (rc_b == 0)
    if rc_b != 0:
        return DiffResult(entry.rel_id, True, mir_checked=False, exe_checked=False, both_failed=True)

    # 2. Compare native .exe bytes
    if not entry.check_native:
        return DiffResult(entry.rel_id, True, mir_checked=mir_checked, exe_checked=False, mir_nondet_typeid=mir_nondet_typeid)

    with tempfile.TemporaryDirectory(prefix="refactor_equiv_") as td:
        dir_b = Path(td) / "b"
        dir_a = Path(td) / "a"
        dir_b.mkdir()
        dir_a.mkdir()
        exe_b_path = dir_b / "out.exe"
        exe_a_path = dir_a / "out.exe"

        bld_b_cmd = _compiler_cmd(before_bin) + ["build"] + std_args + entry.flags + ["-o", str(exe_b_path), inp_arg]
        bld_a_cmd = _compiler_cmd(after_bin) + ["build"] + std_args + entry.flags + ["-o", str(exe_a_path), inp_arg]

        rc_b, _, err_b, exc_b = _run_cmd(bld_b_cmd, root, env, timeout)
        if exc_b is not None:
            return DiffResult(entry.rel_id, False, stage="exe", detail="before build failed: %s" % exc_b)
        rc_a, _, err_a, exc_a = _run_cmd(bld_a_cmd, root, env, timeout)
        if exc_a is not None:
            return DiffResult(entry.rel_id, False, stage="exe", detail="after build failed: %s" % exc_a)

        if rc_b != rc_a:
            return DiffResult(
                entry.rel_id, False, stage="exe",
                detail="build exit code mismatch (before=%d after=%d)" % (rc_b, rc_a),
            )
        norm_err_b = _normalize_output_path_in_bytes(err_b, exe_b_path)
        norm_err_a = _normalize_output_path_in_bytes(err_a, exe_a_path)
        if norm_err_b != norm_err_a:
            return DiffResult(
                entry.rel_id, False, stage="exe",
                detail="build stderr mismatch: %s" % _first_line_diff(norm_err_b, norm_err_a),
            )

        if rc_b != 0:
            return DiffResult(entry.rel_id, True, mir_checked=mir_checked, exe_checked=False, both_failed=True)

        exists_b = exe_b_path.is_file()
        exists_a = exe_a_path.is_file()
        if exists_b != exists_a:
            return DiffResult(
                entry.rel_id, False, stage="exe",
                detail="output .exe presence mismatch (before=%s after=%s)" % (exists_b, exists_a),
            )
        if not exists_b:
            return DiffResult(entry.rel_id, True, mir_checked=mir_checked, exe_checked=False)

        bytes_b = exe_b_path.read_bytes()
        bytes_a = exe_a_path.read_bytes()
        if bytes_b != bytes_a:
            return DiffResult(
                entry.rel_id, False, stage="exe",
                detail="native .exe mismatch (before sha=%s after sha=%s): %s" % (
                    _sha256_hex(bytes_b), _sha256_hex(bytes_a), _first_byte_diff(bytes_b, bytes_a)
                ),
            )

    return DiffResult(entry.rel_id, True, mir_checked=mir_checked, exe_checked=True, mir_nondet_typeid=mir_nondet_typeid)


def run_equivalence(entries, before_bin, after_bin, root, std_root, jobs=2, timeout=60.0, verbose=False):
    """Run comparison over `entries` in parallel, returning list of DiffResult in deterministic order."""
    if jobs < 1:
        jobs = 1
    results_by_idx = [None] * len(entries)
    if jobs == 1 or len(entries) <= 1:
        for idx, entry in enumerate(entries):
            res = compare_entry(entry, before_bin, after_bin, root, std_root, timeout)
            results_by_idx[idx] = res
            if verbose:
                tag = "OK" if res.ok else "DIFF(%s)" % res.stage
                print("[%d/%d] %s %s" % (idx + 1, len(entries), tag, entry.rel_id), flush=True)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = {
                pool.submit(compare_entry, entry, before_bin, after_bin, root, std_root, timeout): idx
                for idx, entry in enumerate(entries)
            }
            done_cnt = 0
            for fut in concurrent.futures.as_completed(futs):
                idx = futs[fut]
                res = fut.result()
                results_by_idx[idx] = res
                done_cnt += 1
                if verbose:
                    tag = "OK" if res.ok else "DIFF(%s)" % res.stage
                    print("[%d/%d] %s %s" % (done_cnt, len(entries), tag, entries[idx].rel_id), flush=True)
    return results_by_idx


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Check MIR and native .exe byte-for-byte equivalence between two axiomc binaries."
    )
    ap.add_argument("--before", required=True, help="Baseline axiomc binary (or .py stub)")
    ap.add_argument("--after", required=True, help="Refactored axiomc binary (or .py stub)")
    ap.add_argument("--jobs", "-j", type=int, default=2, help="Parallel compile workers (default: 2)")
    ap.add_argument("--sample", type=int, default=None, help="Deterministic sample size K")
    ap.add_argument("--seed", type=int, default=0, help="PRNG seed for --sample (default: 0)")
    ap.add_argument("--root", default=None, help="Repository root (default: parent of tools/)")
    ap.add_argument("--std-root", default=None, help="Standard library root (default: <root>/std)")
    ap.add_argument("--corpus", action="append", default=None, help="Corpus dir relative to --root (repeatable)")
    ap.add_argument("--timeout", type=float, default=60.0, help="Per-command timeout seconds (default: 60)")
    ap.add_argument("-v", "--verbose", action="store_true", help="Print per-file progress")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    before_bin = Path(args.before).resolve()
    after_bin = Path(args.after).resolve()
    if not before_bin.is_file():
        print("refactor_equiv: --before not found: %s" % before_bin, file=sys.stderr)
        return 2
    if not after_bin.is_file():
        print("refactor_equiv: --after not found: %s" % after_bin, file=sys.stderr)
        return 2
    if args.jobs < 1:
        print("refactor_equiv: --jobs must be >= 1", file=sys.stderr)
        return 2

    if args.std_root:
        std_root = Path(args.std_root).resolve()
    else:
        cand = root / "std"
        std_root = cand if cand.is_dir() else None

    corpus_dirs = tuple(args.corpus) if args.corpus else DEFAULT_CORPUS
    entries = discover_corpus(root, corpus_dirs)
    if not entries:
        print("refactor_equiv: empty corpus under %s" % (", ".join(corpus_dirs),), file=sys.stderr)
        return 2

    total_corpus = len(entries)
    if args.sample is not None:
        if args.sample < 1:
            print("refactor_equiv: --sample must be >= 1", file=sys.stderr)
            return 2
        entries = select_sample(entries, args.sample, args.seed)

    t0 = time.monotonic()
    results = run_equivalence(
        entries,
        before_bin,
        after_bin,
        root=root,
        std_root=std_root,
        jobs=args.jobs,
        timeout=args.timeout,
        verbose=args.verbose,
    )
    elapsed = time.monotonic() - t0

    diffs = [r for r in results if not r.ok]
    mir_ok = sum(1 for r in results if r.ok and r.mir_checked)
    exe_ok = sum(1 for r in results if r.ok and r.exe_checked)
    both_failed = sum(1 for r in results if r.ok and r.both_failed)
    nondet_mir = sum(1 for r in results if r.ok and r.mir_nondet_typeid)

    if diffs:
        first = diffs[0]
        print("DIFF %s [%s]: %s" % (first.rel_id, first.stage, first.detail))
        print(
            "REFACTOR-EQUIV FAIL: %d/%d differing files (first: %s) in %.1fs"
            % (len(diffs), len(results), first.rel_id, elapsed)
        )
        return 1

    sample_note = " (sample %d/%d seed=%d)" % (len(entries), total_corpus, args.seed) if args.sample is not None else ""
    extra_parts = []
    if nondet_mir:
        extra_parts.append("%d baseline-nondet-typeid MIR normalized" % nondet_mir)
    if both_failed:
        extra_parts.append("%d both-failed-identically" % both_failed)
    extra = (", " + ", ".join(extra_parts)) if extra_parts else ""
    print(
        "REFACTOR-EQUIV OK: %d files checked%s (%d MIR, %d exe%s, 0 diffs) in %.1fs"
        % (len(results), sample_note, mir_ok, exe_ok, extra, elapsed)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
