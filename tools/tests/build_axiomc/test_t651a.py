"""T651a: the Linux-host chain (seed -> A -> B -> C) and the cross build, with stub compilers in real processes.

The stub is a Python script that "compiles" by copying itself to `-o`, so every stage output is a runnable compiler.
On Windows it is started through `bootstrap.stage_argv`; on Linux it is run directly (shebang, mode 0755). The host
under test is pinned (Linux or Windows names and chain), so every test runs on both hosts.
"""

import contextlib
import hashlib
import io
import json
import lzma
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
import bootstrap  # noqa: E402
import build_axiomc  # noqa: E402
import hostenv  # noqa: E402

STUB = """#!%(python)s
import os, sys
me = os.path.abspath(sys.argv[0])
text = open(me, "rb").read()
args = sys.argv[1:]
tag = text.split(b"# TA" b"G ")[1].split()[0].decode()
if args[0] == "version":
    print("stub " + tag)
    sys.exit(0)
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as f:
    f.write(tag + " " + me + "\\n")
if b"# BROKEN" + b"-SEED" in text:
    sys.stderr.write("unknown syntax\\n")
    sys.exit(1)
ballast = bytearray(32 * 1024 * 1024)
for i in range(0, len(ballast), 4096):
    ballast[i] = 1
src = args[1]
out = args[args.index("-o") + 1]
if "--target" in args:
    mode = os.environ.get("STUB_TARGET", "elf")
    if mode == "unknown":
        sys.stderr.write("unknown target\\n")
        sys.exit(2)
    text = (b"\\x7fELF" if mode == "elf" else b"MZ") + b"stub image"
elif not src.endswith("bundle.ax"):
    text = b"smoke:" + open(src, "rb").read()
elif os.environ.get("STUB_NONDET"):
    text += b"# built in " + os.path.basename(os.path.dirname(out)).encode() + b"\\n"
with open(out, "wb") as f:
    f.write(text)
"""


def stub_bytes(tag, broken=False):
    s = STUB % {"python": sys.executable}
    s += "# TAG %s\n" % tag
    if broken:
        s += "# BROKEN-SEED\n"
    return s.encode("utf-8")


class Fixture(unittest.TestCase):
    linux = True

    def setUp(self):
        td = tempfile.TemporaryDirectory(prefix="t651a_")
        self.addCleanup(td.cleanup)
        self.dir = Path(td.name).resolve()
        self.root = self.dir / "root"
        self.out = self.root / "build"
        self.cache = self.dir / "cache"
        self.log = self.dir / "stub.log"
        for rel, text in (("compiler/a.ax", "module compiler.a\n"), ("std/x.ax", "module std.x\n")):
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        self.patch(hostenv, "EXE_SUFFIX", "" if self.linux else ".exe")
        self.patch(bootstrap, "host_has_stage0", lambda: not self.linux)
        self.bundle_targets = []
        self.patch(bootstrap, "load_bundle_text",
                   lambda root, target=None: self.bundle_targets.append(target) or "module bundle\n")
        if os.name == "nt":
            self.patch(bootstrap, "stage_argv", lambda cmd: [sys.executable] + list(cmd))
        env = mock.patch.dict(os.environ, {
            "STUB_LOG": str(self.log), "AXIOM_STAGE_PEAKS_FILE": str(self.dir / "peaks.json"),
            "AXIOM_AVAILABLE_RAM_MB": "100000",
            # a short PATH: the toolchain stripping would otherwise stat every Windows directory WSL appends
            "PATH": str(self.dir)})
        env.start()
        self.addCleanup(env.stop)
        for name in ("STUB_NONDET", "STUB_TARGET"):
            os.environ.pop(name, None)

    def patch(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)

    def publish_seed(self, tag, broken=False, wrong_hash=False):
        data = stub_bytes(tag, broken)
        d = self.root / "bootstrap" / "seed"
        d.mkdir(parents=True, exist_ok=True)
        (d / "axiomc-x86_64-linux.xz").write_bytes(lzma.compress(data))
        digest = hashlib.sha256(data + (b"x" if wrong_hash else b"")).hexdigest()
        (d / "seed.json").write_text(json.dumps({"sha256": digest}), encoding="utf-8")

    def seed_file(self, tag, broken=False):
        p = self.dir / ("seed-" + tag)
        p.write_bytes(stub_bytes(tag, broken))
        os.chmod(p, 0o755)
        return p

    def build(self, *extra, out=True):
        if self.log.exists():
            self.log.unlink()
        argv = ["--root", str(self.root), "--cache-dir", str(self.cache)]
        if out:
            argv += ["--out", str(self.out)]
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = build_axiomc.main(argv + list(extra))
        self.text = so.getvalue() + se.getvalue()
        return rc

    def runs(self):
        """[(tag, compiler path)] of the compiler processes of the last build."""
        if not self.log.exists():
            return []
        return [tuple(line.split(" ", 1)) for line in self.log.read_text(encoding="utf-8").splitlines()]


class LinuxChain(Fixture):
    def test_repository_seed_builds_the_fixed_point_without_exe_names(self):
        self.publish_seed("repo")
        self.assertEqual(self.build(), 0, self.text)
        self.assertEqual([Path(p).name for _t, p in self.runs()], ["axiomc-seed", "axiomc_A", "axiomc2"], self.text)
        for name in ("axiomc", "axiomc2", "axiomc3"):
            self.assertTrue((self.out / name).is_file(), name)
        self.assertEqual((self.out / "axiomc2").read_bytes(), (self.out / "axiomc3").read_bytes())
        self.assertFalse((self.out / "axiomc1").exists())
        names = [f for d in (self.out, self.cache) for _r, _d, fs in os.walk(str(d)) for f in fs]
        self.assertEqual([n for n in names if ".exe" in n], [])
        self.assertIn("FIXED-POINT (O1) OK", self.text)
        self.assertNotIn("STAGE1", self.text.replace("STAGE1-BUNDLE", ""))
        if os.name != "nt":
            self.assertEqual(os.stat(str(self.out / "seed" / "axiomc-seed")).st_mode & 0o777, 0o755)
            self.assertTrue(os.access(str(self.out / "axiomc"), os.X_OK))

    def test_peak_memory_is_above_zero(self):
        self.publish_seed("repo")
        self.assertEqual(self.build(), 0, self.text)
        peaks = re.findall(r"^(?:SEED-A|STAGE[23]) \(O1\) OK: .*peak_ws=([\d.]+)MB, peak_commit=([\d.]+)MB",
                           self.text, re.M)
        self.assertEqual(len(peaks), 3, self.text)
        for ws, commit in peaks:
            self.assertGreater(float(ws), 30.0, self.text)     # the stub holds 32 MB
            self.assertGreater(float(commit), 30.0, self.text)

    def test_second_build_runs_no_compiler(self):
        self.publish_seed("repo")
        self.assertEqual(self.build(), 0, self.text)
        shutil.rmtree(str(self.root / "bootstrap"))
        shutil.rmtree(str(self.cache))
        self.assertEqual(self.build(), 0, self.text)
        self.assertEqual(self.runs(), [], self.text)

    def test_order_is_explicit_then_cache_then_repository(self):
        self.publish_seed("repo")
        self.assertEqual(self.build(), 0, self.text)
        self.publish_seed("repo2")
        # the cached build wins over the repository seed
        self.assertEqual(self.build("--force"), 0, self.text)
        self.assertEqual(Path(self.runs()[0][1]).parent, self.cache, self.text)
        self.assertEqual(self.runs()[0][0], "repo")
        # --seed wins over the cache
        self.assertEqual(self.build("--force", "--seed", str(self.seed_file("mine"))), 0, self.text)
        self.assertEqual(self.runs()[0][0], "mine", self.text)
        # with no cache the repository seed is taken
        shutil.rmtree(str(self.cache))
        self.assertEqual(self.build("--force"), 0, self.text)
        self.assertEqual(self.runs()[0][0], "repo2", self.text)

    def test_wrong_hash_is_refused_and_nothing_runs(self):
        self.publish_seed("repo", wrong_hash=True)
        self.assertEqual(self.build(), 1)
        self.assertIn("wrong hash, refused", self.text)
        self.assertEqual(self.runs(), [])
        self.assertEqual(os.listdir(str(self.out / "seed")), [])

    def test_damaged_seed_file_is_refused(self):
        self.publish_seed("repo")
        xz = self.root / "bootstrap" / "seed" / "axiomc-x86_64-linux.xz"
        xz.write_bytes(xz.read_bytes()[:-20])
        self.assertEqual(self.build(), 1)
        self.assertIn("cannot unpack", self.text)
        self.assertEqual(self.runs(), [])
        self.assertEqual(os.listdir(str(self.out / "seed")), [])

    def test_no_seed_says_what_to_do(self):
        self.assertEqual(self.build(), 1)
        self.assertIn("no seed compiler", self.text)
        self.assertIn("--target x86_64-linux", self.text)

    def test_broken_cached_seed_falls_back_to_the_repository_seed(self):
        self.publish_seed("repo")
        self.assertEqual(self.build(), 0, self.text)
        cached = [p for p in self.cache.iterdir() if not p.name.endswith(".json")]
        self.assertEqual(len(cached), 1)
        cached[0].write_bytes(stub_bytes("stale", broken=True))
        bootstrap.write_manifest(str(cached[0]), bootstrap.make_inputs(
            "stage2", {}, flags={"opt": "O1", "stack_reserve": bootstrap.DEFAULT_STACK_RESERVE}))
        self.assertEqual(self.build("--force"), 0, self.text)
        self.assertIn(build_axiomc.REPO_SEED_NOTICE, self.text)
        self.assertEqual([t for t, _p in self.runs()][:2], ["stale", "repo"], self.text)

    def test_broken_explicit_seed_fails_hard(self):
        self.publish_seed("repo")
        self.assertEqual(self.build("--seed", str(self.seed_file("bad", broken=True))), 1)
        self.assertIn("FAIL seeded A", self.text)
        self.assertEqual([t for t, _p in self.runs()], ["bad"], self.text)
        self.assertEqual(self.build("--seed", str(self.dir / "absent")), 1)
        self.assertIn("explicit seed not found", self.text)

    def test_fixed_point_mismatch_is_reported(self):
        self.publish_seed("repo")
        os.environ["STUB_NONDET"] = "1"
        self.assertEqual(self.build(), 1)
        self.assertIn("seeded fixed-point mismatch", self.text)
        self.assertFalse((self.out / "axiomc2.inputs.json").exists())
        self.assertEqual(list(self.cache.glob("*")), [])

    def test_stage0_options_are_refused(self):
        for extra in (["--stage", "1"], ["--full-chain"], ["--trust-root"], ["--stage0", "x"]):
            self.assertEqual(self.build(*extra), 2, extra)
            self.assertIn("needs axiom0", self.text)

    def test_default_out_is_the_build_directory_of_the_root(self):
        self.publish_seed("repo")
        self.assertEqual(self.build("--target", "x86_64-linux", out=False), 0, self.text)
        self.assertTrue((self.out / "axiomc").is_file())
        self.assertFalse((self.out / "linux").exists())      # the host already is the target

    def test_bootstrap_py_alone(self):
        self.publish_seed("repo")
        so = io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(so):
            rc = bootstrap.main(["--root", str(self.root), "--cache-dir", str(self.cache), "--check-budget",
                                 "--perf-csv", str(self.dir / "perf.csv")])
        self.assertEqual(rc, 0, so.getvalue())
        self.assertTrue((self.out / "axiomc2").is_file())


class CrossBuild(Fixture):
    """A Windows host: the normal chain from a stub stage 0, then `--target x86_64-linux`."""

    linux = False

    def cross(self, *extra):
        stage0 = self.dir / "axiom0.exe"
        if not stage0.exists():
            stage0.write_bytes(stub_bytes("ax0"))
            os.chmod(stage0, 0o755)
        return self.build("--stage0", str(stage0), "--target", "x86_64-linux", *extra)

    def test_builds_the_linux_compiler_and_reuses_it(self):
        self.assertEqual(self.cross(), 0, self.text)
        linux = self.out / "linux" / "axiomc"
        self.assertEqual(linux.read_bytes()[:4], b"\x7fELF")
        self.assertEqual(Path(self.runs()[-1][1]).name, "axiomc2.exe", self.text)
        self.assertIn("CROSS (x86_64-linux) OK", self.text)
        self.assertIn("x86_64-linux", self.bundle_targets)        # the Linux providers, not this host's
        self.assertEqual(self.cross(), 0, self.text)
        self.assertIn("REUSED %s" % linux, self.text)
        self.assertEqual(self.runs(), [], self.text)

    def test_compiler_without_the_target_fails(self):
        for mode, said in (("unknown", "unknown target"), ("pe", "wrote no x86_64-linux file")):
            os.environ["STUB_TARGET"] = mode
            self.assertEqual(self.cross(), 1, mode)
            self.assertIn("FAIL cross build for x86_64-linux", self.text)
            self.assertIn(said, self.text)
            self.assertFalse((self.out / "linux" / "axiomc").exists())

    def test_without_target_nothing_extra_is_built(self):
        stage0 = self.dir / "axiom0.exe"
        stage0.write_bytes(stub_bytes("ax0"))
        os.chmod(stage0, 0o755)
        self.assertEqual(self.build("--stage0", str(stage0)), 0, self.text)
        self.assertFalse((self.out / "linux").exists())
        self.assertIn("STAGE1 OK", self.text)


@unittest.skipIf(os.name == "nt", "POSIX process handling")
class Posix(unittest.TestCase):
    def test_stripped_path_has_no_toolchain(self):
        env = bootstrap.clean_bootstrap_env()
        for d in env["PATH"].split(os.pathsep):
            for tool in ("gcc", "ld", "as", "clang", "cc"):
                self.assertFalse(os.path.isfile(os.path.join(d, tool)), (d, tool))
        self.assertTrue(env["PATH"])
        self.assertEqual(bootstrap.verify_no_external_tools_on_path(env), (True, None))

    def test_killing_a_stage_kills_its_children(self):
        code = ("import subprocess, sys, time\n"
                "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                "print(c.pid, flush=True)\ntime.sleep(60)\n")
        p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
        self.addCleanup(p.stdout.close)
        child = int(p.stdout.readline())
        bootstrap._kill_process_tree(p.pid)
        self.assertEqual(p.wait(timeout=30), -signal.SIGKILL)

        def alive():
            try:
                with open("/proc/%d/stat" % child, "rb") as f:
                    return f.read().rsplit(b")", 1)[1].split()[0] != b"Z"
            except OSError:
                return False

        end = time.monotonic() + 10
        while alive() and time.monotonic() < end:
            time.sleep(0.05)
        self.assertFalse(alive())


if __name__ == "__main__":
    unittest.main()
