#!/usr/bin/env python3
"""gen_selfhost_bundles — generate and stamp live-source selfhost/std test bundles (ADR-0054 D2, T499n).

Single entry point for generating the live-source `.ax` test bundles written by
`tests/selfhost/**/gen_*.py` and the allowlisted `EXTRA_GENERATORS` under `tests/`.
Bundles are build products (git-ignored, not committed): they are regenerated from
committed sources whenever `tests/selfhost/.bundles.stamp` is missing or stale.

Usage:
    python tools/gen_selfhost_bundles.py [--root DIR] [-j N] [--force] [--quiet]
    python tools/gen_selfhost_bundles.py --check [--root DIR] [-j N]
    python tools/gen_selfhost_bundles.py --clean [--root DIR]
    python tools/gen_selfhost_bundles.py --list  [--root DIR]
"""
import concurrent.futures as _cf
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

MANIFEST = "tests/selfhost/generated-files.txt"
STAMP = "tests/selfhost/.bundles.stamp"
GEN_GLOB = ("tests", "selfhost", "**", "gen_*.py")
EXTRA_GENERATORS = (
    "tests/std/async/executor/gen_tests.py",
    "tests/std/async/structured/gen_tests.py",
    "tests/std/async/waker/gen_tests.py",
    "tests/std/async/waker_qa/gen_tests.py",
    "tests/std/channel/gen_tests.py",
    "tests/std/fiber/gen_tests.py",
    "tests/std/sync/gen_tests.py",
    "tests/std/thread/native_panic_hook/gen_tests.py",
    "tests/conformance/p11/e11_3_threads_sync/gen_tests.py",
    "tests/conformance/p11/e11_5_executors/gen_tests.py",
    "tests/perf/p11_executor/gen_tests.py",
)
_EXTRA_SET = frozenset(EXTRA_GENERATORS)
TEMPLATE_ROOT = "tests/selfhost"
DEFAULT_JOBS = 3
GEN_TIMEOUT_S = 1800
_FAIL_RX = re.compile(r"\b(DIFFERS|MISSING)\b")


def _rel(tree, p):
    p = p.strip().strip('"').strip("'")
    if os.path.isabs(p):
        p = os.path.relpath(p, tree)
    return p.replace("\\", "/")


def generators(tree):
    """Relative paths of every live-source bundle generator in `tree`, sorted."""
    tree = os.path.abspath(tree)
    out = glob.glob(os.path.join(tree, *GEN_GLOB), recursive=True)
    found = {_rel(tree, g) for g in out if "__pycache__" not in g}
    for rel in EXTRA_GENERATORS:
        if os.path.isfile(os.path.join(tree, *rel.split("/"))):
            found.add(rel)
    return sorted(found)


def _groups(gens):
    by_dir = {}
    for g in gens:
        by_dir.setdefault(os.path.dirname(g), []).append(g)
    return [by_dir[k] for k in sorted(by_dir)]


def manifest_entries(text):
    return {ln.strip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")}


def manifest_entries_of(tree):
    try:
        with open(os.path.join(tree, MANIFEST), encoding="utf-8") as fh:
            return manifest_entries(fh.read()) - {MANIFEST}
    except OSError:
        return set()


def known_generated(root, head_text=None):
    """Cheap set of generated bundle paths: working-copy manifest, HEAD manifest, *.in templates."""
    root = os.path.abspath(root)
    out = {MANIFEST}
    out |= manifest_entries_of(root)
    if head_text:
        out |= manifest_entries(head_text)
    for tpl in glob.glob(os.path.join(root, *TEMPLATE_ROOT.split("/"), "**", "*.in"), recursive=True):
        out.add(_rel(root, tpl[:-3]))
    return out


def _stamp_inputs(tree):
    """Sorted list of relative file paths hashed into `.bundles.stamp`."""
    tree = os.path.abspath(tree)
    paths = set()
    for fixed in ("tools/gen_selfhost_bundles.py", MANIFEST):
        if os.path.isfile(os.path.join(tree, *fixed.split("/"))):
            paths.add(fixed)
    for g in generators(tree):
        paths.add(g)
    # Compiler and std sources (module closures read by generators)
    for base in ("compiler", "std"):
        bdir = os.path.join(tree, base)
        if not os.path.isdir(bdir):
            continue
        for r, dirs, files in os.walk(bdir):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for f in files:
                paths.add(_rel(tree, os.path.join(r, f)))
    # Shared helpers and templates under tests/selfhost/ (never generated .ax outputs)
    sh_dir = os.path.join(tree, "tests", "selfhost")
    if os.path.isdir(sh_dir):
        for r, dirs, files in os.walk(sh_dir):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for f in files:
                if f.endswith((".py", ".in", ".json")):
                    paths.add(_rel(tree, os.path.join(r, f)))
    # Helper/template files in EXTRA_GENERATORS directories
    for g in EXTRA_GENERATORS:
        gdir = os.path.join(tree, *os.path.dirname(g).split("/"))
        if os.path.isdir(gdir):
            for f in os.listdir(gdir):
                if f.endswith((".py", ".in")) and os.path.isfile(os.path.join(gdir, f)):
                    paths.add(_rel(tree, os.path.join(gdir, f)))
    return sorted(paths)


def compute_stamp(tree):
    """Compute sha256 over generator scripts, shared helpers, templates, and compiler/std inputs."""
    tree = os.path.abspath(tree)
    h = hashlib.sha256()
    for rel in _stamp_inputs(tree):
        fp = os.path.join(tree, *rel.split("/"))
        try:
            with open(fp, "rb") as fh:
                data = fh.read()
        except OSError:
            continue
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(str(len(data)).encode("ascii"))
        h.update(b"\0")
        h.update(data)
        h.update(b"\0")
    return h.hexdigest()


def is_stamp_fresh(tree):
    """True if `.bundles.stamp` matches current inputs and all manifested bundles exist and are non-empty."""
    tree = os.path.abspath(tree)
    stamp_path = os.path.join(tree, *STAMP.split("/"))
    try:
        with open(stamp_path, encoding="utf-8") as fh:
            recorded = fh.read().strip()
    except OSError:
        return False
    if not recorded or recorded != compute_stamp(tree):
        return False
    entries = manifest_entries_of(tree)
    if not entries and generators(tree):
        return False
    for rel in entries:
        fp = os.path.join(tree, *rel.split("/"))
        if not os.path.isfile(fp) or os.path.getsize(fp) == 0:
            return False
    return True


def _run_group(tree, group, check=False):
    """Run one directory's generators sequentially. Returns (outputs, failures, seconds)."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    outputs, failures, t0 = [], [], time.time()
    for g in group:
        args = [sys.executable, os.path.join(tree, *g.split("/"))] + (["--check"] if check else [])
        try:
            r = subprocess.run(args, cwd=tree, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", env=env, timeout=GEN_TIMEOUT_S)
            text, rc = (r.stdout or "") + (r.stderr or ""), r.returncode
        except subprocess.TimeoutExpired:
            text, rc = f"timeout after {GEN_TIMEOUT_S}s", 124
        bad = [ln for ln in text.splitlines() if _FAIL_RX.search(ln)]
        if rc != 0 or (check and bad):
            tail = "\n".join((bad or text.strip().splitlines())[-12:])
            failures.append((g, rc, tail))
        if not check:
            gdir = os.path.dirname(g)
            for ln in text.splitlines():
                if ln.startswith("wrote "):
                    outputs.append(_rel(tree, ln[len("wrote "):]))
                elif g in _EXTRA_SET and ln.startswith("Generated "):
                    rel_name = ln[len("Generated "):].strip()
                    if rel_name:
                        outputs.append(_rel(tree, os.path.join(tree, gdir, rel_name)))
    return outputs, failures, time.time() - t0


class Result:
    def __init__(self, ok, outputs, failures, seconds, ngen, removed=None, skipped=False):
        self.ok = ok
        self.outputs = outputs
        self.failures = failures
        self.seconds = seconds
        self.ngen = ngen
        self.removed = list(removed or [])
        self.skipped = skipped

    def summary(self, what):
        if self.skipped:
            return f"bundles {what}: up to date (stamp hit, {len(self.outputs)} file(s), {self.seconds:.2f}s)"
        s = f"bundles {what}: {self.ngen} generator(s), {len(self.outputs)} file(s)"
        if self.removed:
            s += f", {len(self.removed)} retired"
        s += f", {self.seconds:.1f}s"
        return s + ("" if self.ok else f", {len(self.failures)} FAILED")

    def failure_text(self):
        return "\n".join(f"  {g} (exit {rc}):\n    " + tail.replace("\n", "\n    ")
                         for g, rc, tail in self.failures)


def write_manifest(tree, outputs):
    lines = ["# Files written by live-source bundle generators (tests/selfhost/**/gen_*.py and EXTRA_GENERATORS;",
             "# harness: tools/gen_selfhost_bundles.py).",
             "# Generated build products (git-ignored, stamped at tests/selfhost/.bundles.stamp).",
             "# This manifest stays tracked."]
    data = "\n".join(lines + sorted(set(outputs) - {MANIFEST})) + "\n"
    path = os.path.join(tree, *MANIFEST.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8", newline="") as fh:
                if fh.read() == data:
                    return
        except OSError:
            pass
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(data)


def _write_stamp(tree, digest):
    path = os.path.join(tree, *STAMP.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(digest + "\n")


def clean(tree):
    """Delete every generated bundle listed in the manifest and `.bundles.stamp`."""
    tree = os.path.abspath(tree)
    removed = []
    for rel in sorted(manifest_entries_of(tree)):
        fp = os.path.join(tree, *rel.split("/"))
        if os.path.isfile(fp):
            os.remove(fp)
            removed.append(rel)
    stamp_path = os.path.join(tree, *STAMP.split("/"))
    if os.path.isfile(stamp_path):
        os.remove(stamp_path)
    return removed


def _run_write(tree, jobs=DEFAULT_JOBS, keep=()):
    """Clean previous outputs (so generators never read their own previous output), run all
    generators in parallel (-j jobs), fail on any empty bundle, and return Result."""
    tree = os.path.abspath(tree)
    gens = generators(tree)
    t0 = time.time()
    keep_set = {_rel(tree, p) for p in (keep or ())}
    old_entries = manifest_entries_of(tree)
    # Remove previously manifested outputs before running so no generator can read stale output.
    for rel in old_entries:
        if rel not in keep_set:
            fp = os.path.join(tree, *rel.split("/"))
            if os.path.isfile(fp):
                os.remove(fp)
    outputs, failures = set(), []
    with _cf.ThreadPoolExecutor(max_workers=max(1, int(jobs))) as ex:
        for o, f, _s in ex.map(lambda grp: _run_group(tree, grp, check=False), _groups(gens)):
            outputs.update(o)
            failures += f
    escaped = sorted(o for o in outputs if o.startswith("../") or o == "..")
    for o in escaped:
        failures.append(("(manifest)", 1, f"a generator wrote outside the tree: {o}"))
        outputs.discard(o)
    for o in sorted(outputs):
        fp = os.path.join(tree, *o.split("/"))
        if not os.path.isfile(fp) or os.path.getsize(fp) == 0:
            failures.append(("(empty)", 1, f"generator wrote an empty bundle: {o}"))
    retired = sorted(old_entries - outputs - keep_set - {MANIFEST}) if (not failures and gens) else []
    return Result(not failures, sorted(outputs), failures, time.time() - t0, len(gens), removed=retired)


def ensure_bundles(tree, jobs=DEFAULT_JOBS, force=False, keep=()):
    """Generate bundles if `.bundles.stamp` is missing/stale (or `force=True`)."""
    tree = os.path.abspath(tree)
    t0 = time.time()
    if not force and not keep and is_stamp_fresh(tree):
        entries = sorted(manifest_entries_of(tree))
        return Result(True, entries, [], time.time() - t0, len(generators(tree)), skipped=True)
    r = _run_write(tree, jobs=jobs, keep=keep)
    if r.ok and r.ngen:
        write_manifest(tree, r.outputs)
        _write_stamp(tree, compute_stamp(tree))
    return r


def _copy_clean_tree(src_root, dst_root, skip_rel):
    """Copy `src_root` sources/tests into `dst_root`, omitting `.git`, build dirs, and `skip_rel`."""
    src_root = os.path.abspath(src_root)
    for item in os.listdir(src_root):
        if item in (".git", "_workspaces", "__pycache__", "scratchpad") or item.startswith("build"):
            continue
        sp = os.path.join(src_root, item)
        dp = os.path.join(dst_root, item)
        if os.path.isfile(sp):
            if _rel(src_root, sp) not in skip_rel:
                shutil.copy2(sp, dp)
            continue
        if not os.path.isdir(sp):
            continue
        for cur, dirs, files in os.walk(sp):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            rel_dir = _rel(src_root, cur)
            os.makedirs(os.path.join(dst_root, *rel_dir.split("/")), exist_ok=True)
            for f in files:
                rf = f"{rel_dir}/{f}"
                if rf in skip_rel or rf == STAMP:
                    continue
                shutil.copy2(os.path.join(cur, f), os.path.join(dst_root, *rf.split("/")))


def check(tree, jobs=DEFAULT_JOBS):
    """Regenerate from a clean temp copy and compare every generated bundle byte-for-byte."""
    tree = os.path.abspath(tree)
    t0 = time.time()
    skip_rel = manifest_entries_of(tree) | {STAMP}
    with tempfile.TemporaryDirectory(prefix="axiom-bundles-check-") as tmp:
        _copy_clean_tree(tree, tmp, skip_rel)
        r = _run_write(tmp, jobs=jobs)
        if not r.ok:
            r.seconds = time.time() - t0
            return r
        failures = []
        for rel in r.outputs:
            gen_fp = os.path.join(tmp, *rel.split("/"))
            cur_fp = os.path.join(tree, *rel.split("/"))
            if not os.path.isfile(cur_fp):
                failures.append((rel, 1, f"MISSING: {rel}"))
                continue
            if os.path.getsize(cur_fp) == 0:
                failures.append((rel, 1, f"EMPTY: {rel}"))
                continue
            with open(gen_fp, "rb") as a, open(cur_fp, "rb") as b:
                if a.read() != b.read():
                    failures.append((rel, 1, f"DIFFERS: {rel}"))
        return Result(not failures, r.outputs, failures, time.time() - t0, r.ngen)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    jobs = DEFAULT_JOBS
    force = False
    do_check = False
    do_clean = False
    do_list = False
    quiet = False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--root" and i + 1 < len(argv):
            root, i = os.path.abspath(argv[i + 1]), i + 2
        elif a in ("-j", "--jobs") and i + 1 < len(argv):
            jobs, i = int(argv[i + 1]), i + 2
        elif a == "--force":
            force, i = True, i + 1
        elif a == "--check":
            do_check, i = True, i + 1
        elif a == "--clean":
            do_clean, i = True, i + 1
        elif a == "--list":
            do_list, i = True, i + 1
        elif a in ("-q", "--quiet"):
            quiet, i = True, i + 1
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            print(f"unknown argument: {a}", file=sys.stderr)
            return 2
    if do_list:
        for p in sorted(known_generated(root)):
            print(p)
        return 0
    if do_clean:
        removed = clean(root)
        if not quiet:
            print(f"bundles clean: removed {len(removed)} generated file(s)")
        return 0
    if do_check:
        r = check(root, jobs=jobs)
        if not quiet or not r.ok:
            print(r.summary("check"))
        if not r.ok:
            print(r.failure_text())
        return 0 if r.ok else 1
    r = ensure_bundles(root, jobs=jobs, force=force)
    if not quiet or not r.ok:
        print(r.summary("regen"))
    if not r.ok:
        print(r.failure_text())
    return 0 if r.ok else 1


if __name__ == "__main__":
    sys.exit(main())
