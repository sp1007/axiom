"""T651a QA: failures that must not look like success, and the Linux cases the implementer's tests leave out.

Stub compilers as in test_t651a.py. STUB_DIE=<basename>:<how> makes the compiler with that file name fail:
`rc` (a complete output, then exit 3), `signal` (half an output, then SIGSEGV), `silent` (exit 0, no output), `empty` (exit 0, empty output).
"""

import os
import signal
import stat
import subprocess
import sys
import time
import unittest
from pathlib import Path

import test_t651a as base
from test_t651a import Fixture, bootstrap, stub_bytes

_HOOK = """die = os.environ.get("STUB_DIE", "")
if die and os.path.basename(me).startswith(die.split(":")[0]) and src.endswith("bundle.ax"):
    how = die.split(":")[1]
    if how == "hang":
        import subprocess, time
        kid = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        with open(os.environ["STUB_LOG"] + ".pids", "w") as f:
            f.write(str(os.getpid()) + " " + str(kid.pid))
        time.sleep(120)
    if how != "silent":
        half = {"empty": b"", "signal": text[:len(text) // 2], "rc": text}[how]
        with open(out, "wb") as f:
            f.write(half)
    if how == "rc":
        sys.exit(3)                  # a complete output and a failing exit status
    if how == "signal":
        import signal
        os.kill(os.getpid(), signal.SIGSEGV)
        sys.exit(139)
    sys.exit(0)
if "--target" in args:
"""


def alive(pid):
    try:
        with open("/proc/%d/stat" % pid, "rb") as f:
            return f.read().rsplit(b")", 1)[1].split()[0] != b"Z"
    except OSError:
        return False


class Hooked(Fixture):
    def setUp(self):
        self.patch(base, "STUB", base.STUB.replace('if "--target" in args:\n', _HOOK, 1))
        super().setUp()
        os.environ.pop("STUB_DIE", None)
        self.publish_seed("repo")

    def manifests(self):
        return sorted(p.relative_to(self.out).as_posix() for p in self.out.rglob("*.inputs.json"))

    def change_source(self):
        (self.root / "compiler" / "a.ax").write_text("module compiler.a\n// changed\n", encoding="utf-8")


class Failures(Hooked):
    def test_stage_that_fails_is_never_accepted(self):
        hows = ["rc", "silent", "empty"] + (["signal"] if os.name != "nt" else [])
        # A is seed output, B is A output, C is B output: break each producer in turn
        for who in ("axiomc-seed", "axiomc_A", "axiomc2"):
            for how in hows:
                if how == "empty" and os.name == "nt":
                    continue    # the stage_argv shim runs an empty file as an empty script
                with self.subTest(who=who, how=how):
                    os.environ["STUB_DIE"] = who + ":" + how
                    self.assertEqual(self.build("--force"), 1, self.text)
                    self.assertIn("bootstrap: FAIL", self.text)
                    self.assertNotIn("BUILD-AXIOMC OK", self.text)
                    self.assertEqual(self.manifests(), [], self.text)
                    self.assertEqual(list(self.cache.glob("*")), [], self.text)

    def test_outputs_of_an_earlier_run_are_not_reused_after_a_failure(self):
        self.assertEqual(self.build(), 0, self.text)
        self.change_source()
        os.environ["STUB_DIE"] = "axiomc_A:silent"
        self.assertEqual(self.build(), 1, self.text)
        self.assertNotIn("BUILD-AXIOMC OK", self.text)
        for name in ("axiomc", "axiomc2", "axiomc3"):
            self.assertFalse((self.out / (name + ".inputs.json")).exists(), name)
        os.environ.pop("STUB_DIE")
        self.assertEqual(self.build(), 0, self.text)
        self.assertEqual(len(self.runs()), 3, self.text)     # everything rebuilt, nothing taken from the failed run

    def test_path_with_a_space(self):
        self.root = self.dir / "my root"
        self.out = self.root / "build dir"
        self.cache = self.dir / "the cache"
        for rel in ("compiler/a.ax", "std/x.ax"):
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("module m\n", encoding="utf-8")
        self.publish_seed("repo")
        self.assertEqual(self.build(), 0, self.text)
        self.assertEqual(self.build("--force"), 0, self.text)
        self.assertEqual(Path(self.runs()[0][1]).parent, self.cache, self.text)


@unittest.skipIf(os.name == "nt", "POSIX permissions and signals")
class Posix(Hooked):
    def test_explicit_seed_without_the_execute_bit(self):
        seed = self.seed_file("plain")
        os.chmod(str(seed), 0o644)
        self.assertEqual(self.build("--seed", str(seed)), 0, self.text)
        self.assertEqual(self.runs()[0][0], "plain", self.text)
        self.assertEqual(stat.S_IMODE(os.stat(str(seed)).st_mode), 0o644)   # the caller's file is untouched

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root ignores permissions")
    def test_read_only_cache_directory_is_not_reported_as_success_without_cause(self):
        self.cache.mkdir()
        os.chmod(str(self.cache), 0o555)
        self.addCleanup(os.chmod, str(self.cache), 0o755)
        try:
            rc = self.build()
        except PermissionError:
            return              # a traceback: the process ends non-zero
        self.assertNotEqual(rc, 0, self.text)

    def test_sigterm_and_sigint_kill_the_whole_tree(self):
        driver = ("import sys\nsys.path[:0] = [%r, %r]\n"
                  "from unittest import mock\nimport bootstrap, build_axiomc, hostenv\n"
                  "bootstrap.load_bundle_text = lambda root: 'module bundle\\n'\n"
                  "sys.exit(build_axiomc.main(sys.argv[1:]))\n" % (str(base.TOOLS), str(Path(__file__).parent)))
        for signum in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signum=signum):
                pids = Path(str(self.log) + ".pids")
                if pids.exists():
                    pids.unlink()
                env = dict(os.environ, STUB_DIE="axiomc_A:hang")
                p = subprocess.Popen(
                    [sys.executable, "-c", driver, "--root", str(self.root), "--cache-dir", str(self.cache),
                     "--out", str(self.out), "--force"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    preexec_fn=lambda: signal.signal(signal.SIGINT, signal.default_int_handler))
                end = time.monotonic() + 60
                while not (pids.exists() and len(pids.read_text().split()) == 2) and time.monotonic() < end:
                    time.sleep(0.05)
                compiler, child = [int(x) for x in pids.read_text().split()]
                p.send_signal(signum)           # only the tool, not its process group
                out, _err = p.communicate(timeout=60)
                self.assertNotEqual(p.returncode, 0)
                self.assertNotIn(b"BUILD-AXIOMC OK", out)
                end = time.monotonic() + 10
                while (alive(compiler) or alive(child)) and time.monotonic() < end:
                    time.sleep(0.05)
                self.assertFalse(alive(compiler), "compiler left running")
                self.assertFalse(alive(child), "child of the compiler left running")
                self.assertEqual(self.manifests(), [])


if __name__ == "__main__":
    unittest.main()
