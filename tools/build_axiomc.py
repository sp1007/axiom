#!/usr/bin/env python3
"""Standard per-task build driver for the self-hosted Axiom compiler `axiomc` (T087; SPEC-20 §7, ADR-0005 §15).

Usage:
    python tools/build_axiomc.py [--out <dir>]          (default <dir>: <root>/build)
    python tools/build_axiomc.py --target x86_64-linux  (Windows: also builds <dir>/linux/axiomc)

The command is the same on Windows and Linux. On Linux the results are `<dir>/axiomc` and `<dir>/axiomc2` (no
suffix) and there is no Stage 0 and no Stage 1: see "Linux host" in tools/bootstrap.py (T651a). The names with
`.exe` below are the Windows ones.

Python 3 standard library only.
1. Ensures `axiom0.exe` exists in `<out>` (building `bootstrap/axiom0` via CMake/Ninja if absent).
2. Invokes `tools/bootstrap.py` with host C/linker toolchains stripped from `PATH` and
   `SOURCE_DATE_EPOCH=0` to build Stage-1 (`axiomc1.exe`) and Stage-2 (`axiomc2.exe`, plus
   `axiomc.exe`) inside `<out>`.
3. Reuses a Stage-0/1/2 binary only when its input manifest `<bin>.inputs.json` matches exactly (T444c, REQ-BLD-028):
   sha256 of every `compiler/**/*.ax` and `std/**/*.ax|toml` source (axiom0: of every file under
   `bootstrap/axiom0`), the bundle text, the producing compiler binary and the stage flags. File mtimes are never
   consulted (a snapshot keeps main-tree mtimes, so an edited file can be older than the binary). Each binary
   prints `REUSED <bin> (inputs <hash16>)` or `REBUILT <bin> (reason)`; pass `--force` to rebuild everything.
4. Seeded fast bootstrap (T487) falls back to the full chain (T423f): when the seed was chosen by `auto` (the default,
   or a literal `--seed auto`) and stage "seeded A" (A = seed(new sources)) fails to compile -- a new host intrinsic or
   new syntax the cached seed does not know -- the same invocation prints
   `bootstrap: seeded A failed, falling back to full chain` and reruns the full `axiom0 -> c1 -> c2 (-> c3)` chain,
   whose result becomes the new cached seed. An explicit `--seed <path>` still fails hard (the caller asked for that
   seed); a failure of any later seeded stage (B, C, B == C, stage-0 smoke parity) is never retried.
5. Memory (T780, ADR-0064 D6): the compile stages are heavy (about 5 GB each) and run strictly one at a time -- the
   chain is sequential and `bootstrap.heavy_stage` asserts it (a concurrent heavy stage is an AssertionError). Before
   a stage starts, free RAM must cover that stage's last recorded peak + 10 %; otherwise the build logs
   `bootstrap: waiting for memory ...`, polls up to 10 minutes and then proceeds with a warning (it never fails for
   lack of RAM). The cmake build of axiom0 (`--parallel 2`) is not a heavy stage.
6. Stage-1 bundle (T794): by default axiom0 compiles the reduced bundle (functions a compiler build never executes
   are stubs, see tools/bootstrap.py); stage 2/3 compile the complete bundle. `--full-stage1-bundle` restores the old
   behaviour; a failure the reduction can explain falls back to it with a WARNING.
7. Repository seed (T651h): `bootstrap/seed/` holds the compiler for x86_64-linux of one recorded commit, so that
   a clean Linux machine needs nothing else (bootstrap.unpack_repo_seed checks its hash before the first run).
   `--verify-seed` and `--refresh-seed [<commit>]` (Windows) rebuild it from that commit in a temporary worktree
   and compare or rewrite; see bootstrap/seed/README.md.
"""

import argparse
import hashlib
import json
import lzma
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bootstrap  # noqa: E402


SEEDED_A_FAIL_MARKER = "bootstrap: FAIL seeded A"
FALLBACK_NOTICE = "bootstrap: seeded A failed, falling back to full chain"
# T794: a failure that the reduced stage-1 bundle can cause (axiom0 rejecting it, or the reduced axiomc1 reaching a
# stubbed function) is retried once with the complete bundle, loudly: the build stays correct, only the memory
# headroom is lost until the stub list is regenerated.
REDUCED_FAIL_MARKERS = ("bootstrap: FAIL stage1", bootstrap.STAGE1_STUB_MARKER, "rc=%d" % bootstrap.STAGE1_STUB_EXIT)
REDUCED_FALLBACK_NOTICE = (
    "WARNING: build_axiomc: the reduced stage-1 bundle failed; rebuilding stage 1 from the complete bundle. "
    "Regenerate the stub list: python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>"
)
REPO_SEED_NOTICE = "bootstrap: seeded A failed with the cached seed, retrying with the repository seed"


class _StderrTee(object):
    """Forward everything written to stderr unchanged and keep a copy (to recognise the seeded-A failure line)."""

    def __init__(self, inner):
        self.inner = inner
        self.parts = []

    def write(self, text):
        self.parts.append(text)
        return self.inner.write(text)

    def flush(self):
        return self.inner.flush()

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def text(self):
        return "".join(self.parts)


def run_with_stage1_fallback(boot_argv, allow_full_chain_fallback):
    """`run_bootstrap`; a failure the reduced stage-1 bundle can explain is retried with `--stage1-bundle full`."""
    if "reduced" not in boot_argv:
        return run_bootstrap(boot_argv, allow_full_chain_fallback)
    real_stderr = sys.stderr
    tee = _StderrTee(real_stderr)
    sys.stderr = tee
    try:
        rc = run_bootstrap(boot_argv, allow_full_chain_fallback)
    finally:
        sys.stderr = real_stderr
    # Nothing stubbed: both bundles are identical, a retry cannot help.
    if rc == 0 or not bootstrap.stage1_stubbed_count or not any(m in tee.text() for m in REDUCED_FAIL_MARKERS):
        return rc
    print(REDUCED_FALLBACK_NOTICE, flush=True)
    return run_bootstrap(["full" if tok == "reduced" else tok for tok in boot_argv], allow_full_chain_fallback)


def run_bootstrap(boot_argv, allow_full_chain_fallback):
    """Run `bootstrap.main(boot_argv)`; with `allow_full_chain_fallback`, rerun it as a full chain when it failed
    because the seed could not compile the new sources (stage "seeded A")."""
    if not allow_full_chain_fallback:
        return bootstrap.main(boot_argv)
    real_stderr = sys.stderr
    tee = _StderrTee(real_stderr)
    sys.stderr = tee
    try:
        rc = bootstrap.main(boot_argv)
    finally:
        sys.stderr = real_stderr
    if rc == 0 or SEEDED_A_FAIL_MARKER not in tee.text():
        return rc
    if not bootstrap.host_has_stage0():
        # no full chain here: the next seed in the order is the repository one
        root = boot_argv[boot_argv.index("--root") + 1] if "--root" in boot_argv else ROOT
        if bootstrap.seed_source not in ("cache", "built") or not bootstrap.repo_seed_present(root):
            return rc
        print(REPO_SEED_NOTICE, flush=True)
        return bootstrap.main(boot_argv + ["--no-cached-seed"])
    print(FALLBACK_NOTICE, flush=True)
    chain_argv = []
    skip = False
    for tok in boot_argv:
        if skip:
            skip = False
        elif tok == "--seed":
            skip = True
        else:
            chain_argv.append(tok)
    chain_argv.append("--full-chain")
    return bootstrap.main(chain_argv)


def find_cmake_and_ninja_env():
    env = dict(os.environ)
    if shutil.which("cmake", path=env.get("PATH")) is None:
        msys_bin = r"C:\msys64\ucrt64\bin"
        if os.path.isdir(msys_bin):
            env["PATH"] = msys_bin + os.pathsep + env.get("PATH", "")
    return env


def stage0_inputs(src_dir, cc, build_type):
    """Expected-inputs record of `axiom0.exe`: content of every file under `src_dir` (C sources, headers, CMake
    files; build output directories and binaries skipped, see bootstrap.hash_tree) plus cc and build type."""
    files = bootstrap.hash_tree(src_dir, "bootstrap/axiom0")
    return bootstrap.make_inputs("axiom0", files, flags={"cc": cc, "build_type": build_type})


def read_cmake_cache(out_dir):
    """`{NAME: value}` of the `NAME:TYPE=value` entries of `<out_dir>/CMakeCache.txt`; `None` when there is no cache."""
    path = os.path.join(out_dir, "CMakeCache.txt")
    if not os.path.isfile(path):
        return None
    entries = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("//") or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            entries[key.split(":", 1)[0]] = value
    return entries


def _compiler_name(cc):
    """Comparable form of a compiler setting: `gcc`, `C:/msys64/ucrt64/bin/gcc.exe` and `GCC.EXE` all give `gcc`."""
    name = os.path.basename((cc or "").replace("\\", "/")).lower()
    return name[:-4] if name.endswith(".exe") else name


def cache_disagreement(cache, cc, build_type):
    """Human-readable description of how a CMake cache differs from the requested compiler/build type, or `None`."""
    problems = []
    if _compiler_name(cache.get("CMAKE_C_COMPILER", "")) != _compiler_name(cc):
        problems.append("CMAKE_C_COMPILER is %r, requested %r" % (cache.get("CMAKE_C_COMPILER", ""), cc))
    if cache.get("CMAKE_BUILD_TYPE", "") != build_type:
        problems.append("CMAKE_BUILD_TYPE is %r, requested %r" % (cache.get("CMAKE_BUILD_TYPE", ""), build_type))
    return "; ".join(problems) if problems else None


def wipe_cmake_cache(out_dir):
    """Delete `CMakeCache.txt` and `CMakeFiles/` so the next configure starts from a clean cache."""
    cache = os.path.join(out_dir, "CMakeCache.txt")
    if os.path.isfile(cache):
        os.remove(cache)
    shutil.rmtree(os.path.join(out_dir, "CMakeFiles"), ignore_errors=True)


def ensure_stage0(out_dir, root, explicit_stage0=None, cc="clang", build_type="Release"):
    if explicit_stage0:
        p = os.path.abspath(explicit_stage0)
        if not os.path.isfile(p):
            raise RuntimeError("explicit --stage0 binary not found: %s" % p)
        return p

    cand = os.path.join(out_dir, bootstrap.exe_name("axiom0"))

    # Check if out_dir is inside a snapshot that has its own bootstrap/axiom0
    snap_root = os.path.dirname(out_dir)
    src_dir = os.path.join(snap_root, "bootstrap", "axiom0")
    if not os.path.isfile(os.path.join(src_dir, "CMakeLists.txt")):
        src_dir = os.path.join(root, "bootstrap", "axiom0")

    expected = stage0_inputs(src_dir, cc, build_type)
    why = bootstrap.reuse_blocker(cand, expected)
    if why is None:
        print("REUSED %s (inputs %s)" % (cand, expected["inputs_hash"][:16]))
        return cand
    # An existing build tree may consider its outputs up to date by mtime although a source changed with an older
    # mtime (snapshot copies keep main-tree mtimes): rebuild from clean so the content change is honoured.
    clean_first = os.path.isfile(cand) or os.path.isfile(os.path.join(out_dir, "build.ninja"))
    bootstrap.drop_manifest(cand)

    env = find_cmake_and_ninja_env()
    os.makedirs(out_dir, exist_ok=True)
    # A build dir first configured with another compiler / build type (e.g. the QA gcc command, no build type = Debug)
    # keeps stale cache entries that survive a re-configure: wipe the cache so the requested values really apply.
    old_cache = read_cmake_cache(out_dir)
    if old_cache is not None:
        stale = cache_disagreement(old_cache, cc, build_type)
        if stale is not None:
            print("stage0: build dir cache disagrees with the request (%s); clean configure" % stale)
            wipe_cmake_cache(out_dir)
            clean_first = True
    cfg_cmd = [
        "cmake",
        "-S",
        src_dir,
        "-B",
        out_dir,
        "-G",
        "Ninja",
        "-DCMAKE_C_COMPILER=%s" % cc,
        "-DCMAKE_BUILD_TYPE=%s" % build_type,
    ]
    r = subprocess.run(cfg_cmd, cwd=root, env=env)
    if r.returncode != 0:
        raise RuntimeError("cmake configure failed with exit code %d" % r.returncode)

    bld_cmd = ["cmake", "--build", out_dir, "--config", build_type, "--parallel", "2"]
    if clean_first:
        bld_cmd.append("--clean-first")
    r = subprocess.run(bld_cmd, cwd=root, env=env)
    if r.returncode != 0:
        raise RuntimeError("cmake build failed with exit code %d" % r.returncode)

    if not os.path.isfile(cand):
        raise RuntimeError("stage0 binary was not produced at %s" % cand)
    # Never record in the manifest something other than what the build tree was configured with (T449e).
    built_cache = read_cmake_cache(out_dir)
    if built_cache is None:
        raise RuntimeError("stage0 build left no CMakeCache.txt in %s; cannot verify build type %s / compiler %s"
                           % (out_dir, build_type, cc))
    bad = cache_disagreement(built_cache, cc, build_type)
    if bad is not None:
        raise RuntimeError("stage0 build type/compiler mismatch: the manifest would record build_type=%s cc=%s but "
                           "%s (%s); refusing to write a manifest that disagrees with the binary"
                           % (build_type, cc, bad, os.path.join(out_dir, "CMakeCache.txt")))
    bootstrap.write_manifest(cand, expected)
    print("REBUILT %s (%s)" % (cand, why))
    return cand


# ---------------------------------------------------------------------------------------------------------------
# The repository seed (T651h).
# ---------------------------------------------------------------------------------------------------------------

SEED_TARGET = "x86_64-linux"
# How the seed is made from a checkout of the recorded commit (also written to seed.json).
SEED_BUILD_ARGS = ["--full-chain", "--target", SEED_TARGET]
SEED_BUILD_COMMANDS = [
    "git worktree add --detach <dir> <source_commit>",
    "python <dir>/tools/build_axiomc.py --out <build> " + " ".join(SEED_BUILD_ARGS),
    "xz -9e <build>/linux/axiomc",
]


def _git(root, *args):
    r = subprocess.run(["git", "-C", root, "-c", "core.longpaths=true"] + list(args), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise bootstrap.SeedError("git %s failed: %s" % (args[0], r.stderr.decode("utf-8", "replace").strip()))
    return r.stdout.decode("utf-8", "replace").strip()


def private_paths(data, paths):
    """The local paths that occur in `data` (the repository is public): `paths` and any home or mount directory."""
    needles = ["/home/", "/mnt/", "\\Users\\", "/Users/"]
    for p in paths:
        needles += [p.replace("\\", "/"), p.replace("/", "\\")]
    low = data.lower()
    return sorted(set(n for n in needles if len(n) > 3 and n.lower().encode("utf-8") in low))


def write_seed_files(root, data, commit):
    """Write `bootstrap/seed/<name>.xz` and `seed.json` for the compiler `data` built from `commit`."""
    packed_path = os.path.join(root, *bootstrap.REPO_SEED_REL.split("/"))
    info_path = os.path.join(root, *bootstrap.REPO_SEED_JSON_REL.split("/"))
    packed = lzma.compress(data, preset=9 | lzma.PRESET_EXTREME)
    info = {
        "file": os.path.basename(packed_path),
        "target": SEED_TARGET,
        "source_commit": commit,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
        "packed_sha256": hashlib.sha256(packed).hexdigest(),
        "packed_size": len(packed),
        "build_commands": SEED_BUILD_COMMANDS,
    }
    os.makedirs(os.path.dirname(packed_path), exist_ok=True)
    text = (json.dumps(info, indent=2) + "\n").encode("utf-8")
    for path, content in ((packed_path, packed), (info_path, text)):
        with open(path + ".tmp", "wb") as f:
            f.write(content)
        os.replace(path + ".tmp", path)
    return info


def build_seed_from_commit(root, commit, work):
    """Build the Linux compiler of `commit` in a temporary worktree under `work` and return its bytes."""
    src = os.path.join(work, "src")
    out = os.path.join(work, "build")
    _git(root, "worktree", "add", "--detach", src, commit)
    try:
        cmd = [sys.executable, os.path.join(src, "tools", "build_axiomc.py"), "--out", out,
               "--cache-dir", os.path.join(work, "cache")] + SEED_BUILD_ARGS
        sys.stdout.flush()
        rc = subprocess.run(cmd, cwd=src, stdin=subprocess.DEVNULL).returncode
        if rc != 0:
            raise bootstrap.SeedError("the build of %s failed with exit code %d" % (commit, rc))
        with open(os.path.join(out, "linux", "axiomc"), "rb") as f:
            return f.read()
    finally:
        _git(root, "worktree", "remove", "--force", src)


def verify_seed(root):
    """`--verify-seed`: the packed file unpacks to the recorded hash, and the recorded commit builds that hash."""
    with tempfile.TemporaryDirectory(prefix="axiom-seed-", ignore_cleanup_errors=True) as work:
        if not bootstrap.repo_seed_present(root):
            raise bootstrap.SeedError("no %s" % bootstrap.REPO_SEED_REL)
        bootstrap.unpack_repo_seed(root, work)
        info_path = os.path.join(root, *bootstrap.REPO_SEED_JSON_REL.split("/"))
        with open(info_path, "r", encoding="utf-8") as f:
            info = json.load(f)
        commit, want = info.get("source_commit"), info["sha256"].lower()
        if not commit:
            raise bootstrap.SeedError('no "source_commit" in %s' % info_path)
        got = hashlib.sha256(build_seed_from_commit(root, commit, work)).hexdigest()
    if got != want:
        raise bootstrap.SeedError("wrong hash, refused: commit %s builds sha256 %s but seed.json says %s"
                                  % (commit, got, want))
    print("VERIFY-SEED OK: commit %s builds the repository seed (sha256=%s)" % (commit, got))


def refresh_seed(root, rev):
    """`--refresh-seed`: build the compiler of `rev` (a commit of this branch) and write both seed files."""
    commit = _git(root, "rev-parse", "--verify", rev + "^{commit}")
    _git(root, "merge-base", "--is-ancestor", commit, "HEAD")
    with tempfile.TemporaryDirectory(prefix="axiom-seed-", ignore_cleanup_errors=True) as work:
        data = build_seed_from_commit(root, commit, work)
        found = private_paths(data, [work, root, os.path.expanduser("~")])
    if found:
        raise bootstrap.SeedError("refused: the compiler contains local paths: %s" % ", ".join(found))
    info = write_seed_files(root, data, commit)
    print("REFRESH-SEED OK: commit %s, %d bytes (%d packed), sha256=%s"
          % (commit, info["size"], info["packed_size"], info["sha256"]))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass

    ap = argparse.ArgumentParser(description="Build the Stage-2 self-hosted Axiom compiler (axiomc) into --out <dir>.")
    ap.add_argument("--out", default=None, help="Target build directory (default: <root>/build)")
    ap.add_argument(
        "--target",
        choices=sorted(bootstrap.CROSS_TARGETS),
        default=None,
        help="After the normal chain also build the compiler for this system into <out>/linux/axiomc "
        "(nothing extra when the host already is that system)",
    )
    ap.add_argument("--root", default=ROOT, help="Repository root directory")
    ap.add_argument("--stage0", default=None, help="Optional explicit path to Stage-0 compiler (axiom0.exe)")
    ap.add_argument("--std-root", default=None, help="Optional explicit path to std/ directory")
    ap.add_argument("--stage", type=int, choices=(1, 2, 3), default=2, help="Bootstrap stage to build (default: 2)")
    ap.add_argument("--opt", choices=("O0", "O1", "both"), default="O1", help="Stage-2/3 optimization level (default: O1)")
    ap.add_argument(
        "--seed",
        default=None,
        help="Seed Stage-2 compiler path for seeded fast bootstrap (A=seed(src), B=A(src), C=B(src), B==C), "
        "or 'auto' (default when not --force/--full-chain/--trust-root) to resolve from --cache-dir (T487); "
        "with 'auto' a seed that cannot compile the new sources falls back to the full chain (T423f), "
        "an explicit path fails hard",
    )
    ap.add_argument(
        "--cache-dir",
        default=None,
        help="Content-addressed Stage-2 compiler cache directory (default: <main_checkout>/_workspaces/artifacts/compiler-cache)",
    )
    ap.add_argument(
        "--full-chain",
        action="store_true",
        help="Force the full axiom0 -> c1 -> c2 (-> c3) chain, disabling seeded mode",
    )
    ap.add_argument(
        "--trust-root",
        action="store_true",
        help="Run the full axiom0 -> c1 -> c2 -> c3 trust-root chain and verify c2 == B byte-identical against the seed",
    )
    ap.add_argument(
        "--no-stage0-smoke",
        action="store_true",
        help="Skip the stage-0 smoke-set .exe byte-parity guard between axiomc1 and seeded B",
    )
    ap.add_argument("--force", action="store_true", help="Rebuild every stage even when the input manifests match")
    ap.add_argument(
        "--full-stage1-bundle",
        action="store_true",
        help="Let axiom0 compile the complete bundle to axiomc1 (needs about 4.3 GB; default: the reduced bundle "
        "of T794, same axiomc2). Implied by --trust-root",
    )
    ap.add_argument("--time-passes", action="store_true", help="Report per-pass timings")
    ap.add_argument(
        "--low-memory",
        action="store_true",
        help="Build self-hosted stages with --low-memory per-module compilation (ADR-0064 D5 / B6)",
    )
    seed_mode = ap.add_mutually_exclusive_group()
    seed_mode.add_argument(
        "--verify-seed",
        action="store_true",
        help="Windows: rebuild the commit recorded in bootstrap/seed/seed.json and compare the hashes (nothing else)",
    )
    seed_mode.add_argument(
        "--refresh-seed",
        nargs="?",
        const="HEAD",
        metavar="COMMIT",
        help="Windows: write bootstrap/seed/ anew from a commit of this branch (default HEAD; nothing else)",
    )
    args = ap.parse_args(argv)

    root = os.path.abspath(args.root)
    out_dir = os.path.abspath(args.out or os.path.join(root, "build"))
    has_stage0 = bootstrap.host_has_stage0()
    if args.verify_seed or args.refresh_seed:
        if not has_stage0:
            print("build_axiomc: error: %s needs axiom0, which only a Windows host has"
                  % ("--verify-seed" if args.verify_seed else "--refresh-seed"), file=sys.stderr)
            return 2
        try:
            if args.verify_seed:
                verify_seed(root)
            else:
                refresh_seed(root, args.refresh_seed)
        except (bootstrap.SeedError, OSError, ValueError, KeyError) as exc:
            print("build_axiomc: error: %s" % exc, file=sys.stderr)
            return 1
        return 0
    if args.target and has_stage0 and args.stage < 2:
        print("build_axiomc: error: --target needs --stage 2 or 3", file=sys.stderr)
        return 2
    if not has_stage0:
        for name, given in (("--stage0", args.stage0), ("--full-chain", args.full_chain),
                            ("--trust-root", args.trust_root), ("--stage 1", args.stage == 1)):
            if given:
                print("build_axiomc: error: %s needs axiom0, which only a Windows host has; this host builds "
                      "seed -> A -> B -> C" % name, file=sys.stderr)
                return 2
    os.makedirs(out_dir, exist_ok=True)

    # If out_dir is inside a task snapshot (`build-snap-<ID>/build`) that has its own compiler/ and std/ tree,
    # prefer the snapshot root when `--root` was not explicitly overridden.
    snap_parent = os.path.dirname(out_dir)
    if (
        os.path.abspath(args.root) == os.path.abspath(ROOT)
        and os.path.isdir(os.path.join(snap_parent, "compiler"))
        and os.path.isdir(os.path.join(snap_parent, "std"))
    ):
        effective_root = snap_parent
    else:
        effective_root = root

    stage0 = None
    if has_stage0:
        try:
            stage0 = ensure_stage0(out_dir, effective_root, explicit_stage0=args.stage0)
        except RuntimeError as exc:
            print("build_axiomc: error: %s" % exc, file=sys.stderr)
            return 1

    std_root = os.path.abspath(args.std_root) if args.std_root else os.path.join(effective_root, "std")
    axiomc1 = os.path.join(out_dir, bootstrap.exe_name("axiomc1"))
    axiomc2 = os.path.join(out_dir, bootstrap.exe_name("axiomc2"))
    axiomc = os.path.join(out_dir, bootstrap.exe_name("axiomc"))
    eff_cache_dir = os.path.abspath(args.cache_dir) if args.cache_dir else bootstrap.default_compiler_cache_dir(effective_root)

    eff_seed = args.seed
    # A host without stage 0 always builds from a seed, so `auto` also covers --force there.
    if eff_seed is None and args.stage >= 2 and not args.full_chain and not args.trust_root and (
            not args.force or not has_stage0):
        eff_seed = "auto"

    boot_argv = [
        "--root",
        effective_root,
        "--build-dir",
        out_dir,
        "--out",
        axiomc1,
        "--std-root",
        std_root,
        "--stage",
        str(args.stage),
        "--stage2-opt",
        args.opt,
        "--cache-dir",
        eff_cache_dir,
        "--stage1-bundle",
        "full" if args.full_stage1_bundle or args.trust_root else "reduced",
    ]
    if stage0:
        boot_argv[2:2] = ["--stage0", stage0]
    if eff_seed:
        boot_argv.extend(["--seed", eff_seed])
    if args.full_chain:
        boot_argv.append("--full-chain")
    if args.trust_root:
        boot_argv.append("--trust-root")
    if args.no_stage0_smoke:
        boot_argv.append("--no-stage0-smoke")
    if not args.force:
        boot_argv.append("--reuse-existing")
    if args.time_passes:
        boot_argv.append("--time-passes")
    if args.low_memory:
        boot_argv.append("--low-memory")

    # T423f: only an `auto` seed (the cached one, not a path the caller chose) may fall back to the full chain.
    fallback_ok = eff_seed == "auto" and not args.full_chain and not args.trust_root
    rc = run_with_stage1_fallback(boot_argv, fallback_ok)
    if rc != 0:
        return rc

    if args.stage >= 2 and not os.path.isfile(axiomc2):
        axiomc2_o0 = os.path.join(out_dir, bootstrap.exe_name("axiomc2_O0"))
        if os.path.isfile(axiomc2_o0):
            bootstrap.safe_copy_binary(axiomc2_o0, axiomc2)
            mp_o0 = bootstrap.manifest_path(axiomc2_o0)
            if os.path.isfile(mp_o0):
                shutil.copy2(mp_o0, bootstrap.manifest_path(axiomc2))

    target_bin = axiomc2 if args.stage >= 2 else axiomc1
    if not os.path.isfile(target_bin):
        print("build_axiomc: error: expected binary not found at %s" % target_bin, file=sys.stderr)
        return 1

    if os.path.abspath(target_bin) != os.path.abspath(axiomc):
        bootstrap.safe_copy_binary(target_bin, axiomc)
        target_mp = bootstrap.manifest_path(target_bin)
        if os.path.isfile(target_mp):
            shutil.copy2(target_mp, bootstrap.manifest_path(axiomc))
        else:
            bootstrap.drop_manifest(axiomc)

    # Smoke-check the built compiler
    smoke = subprocess.run(
        bootstrap.stage_argv([target_bin, "version"]),
        cwd=effective_root,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if smoke.returncode != 0:
        print("build_axiomc: error: '%s version' failed with rc=%d" % (target_bin, smoke.returncode), file=sys.stderr)
        return 1

    sz = os.path.getsize(target_bin)
    digest = bootstrap.sha256_file(target_bin)
    print(
        "BUILD-AXIOMC OK: %s (also %s) size=%d sha256=%s"
        % (target_bin, axiomc, sz, digest)
    )
    if args.target and has_stage0:
        opt = "O0" if args.opt == "O0" else "O1"
        if not bootstrap.cross_build(target_bin, args.target, effective_root, std_root, out_dir, opt_level=opt,
                                     time_passes=args.time_passes, reuse_existing=not args.force,
                                     low_memory=args.low_memory):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
