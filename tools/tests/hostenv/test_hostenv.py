"""Self-tests of tools/hostenv.py and of the Linux-program support of axtest (T651c).

Run with `python tools/tests/hostenv/run_selftests.py`. The tests that execute a Linux program need a Linux x86-64
host or a WSL distribution with python3 and are skipped (and say so) elsewhere; the SKIP behaviour of a host without
a runner is tested everywhere. Standard library only.
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "tests" / "axtest"))
import hostenv  # noqa: E402
import stubcc  # noqa: E402
import test_axtest  # noqa: E402

LINUX = "x86_64-linux"
NO_WSL = {hostenv.WSL_ENV: "none"}
needs_runner = unittest.skipUnless(hostenv.linux_runner(), "no Linux runner: " + hostenv.linux_runner().reason)
on_windows = unittest.skipUnless(hostenv.WINDOWS, "WSL is the Windows route")
on_posix = unittest.skipIf(hostenv.WINDOWS, "POSIX host only")


def src(*ops, extra=()):
    head = ["// test: run", "// modes: native", "// target: " + LINUX] + ["// " + e for e in extra]
    return "\n".join(head + ["//@ " + o for o in ops]) + "\n"


class Scratch(test_axtest.Case):
    """A scratch repository root driven by the real runner and the stub compiler."""


class PureTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(hostenv.exe_name("a.b"), "a.b.exe" if os.name == "nt" else "a.b")
        self.assertEqual(hostenv.default_compiler_arg(),
                         "build/axiomc2.exe" if os.name == "nt" else "build/axiomc2")
        self.assertEqual(hostenv.default_compiler_arg("axiom0"),
                         "build/axiom0.exe" if os.name == "nt" else "build/axiomc2")

    def test_targets(self):
        for t in (LINUX, "x86_64-unknown-linux-gnu"):
            self.assertTrue(hostenv.is_linux_target(t), t)
        for t in (None, "", "x86_64-windows", "x86_64-pc-windows-msvc", "linuxish"):
            self.assertFalse(hostenv.is_linux_target(t), t)
        self.assertTrue(hostenv.is_windows_target("x86_64-pc-windows-msvc"))

    def test_skip_reason_needs_the_marker_and_the_code(self):
        self.assertEqual(hostenv.skip_reason(77, b"ok\nSKIP: no WSL\n"), "no WSL")
        self.assertEqual(hostenv.skip_reason(77, b"SKIP: no WSL\r\n"), "no WSL")
        self.assertIsNone(hostenv.skip_reason(77, b"done\n"))
        self.assertIsNone(hostenv.skip_reason(77, b""))
        self.assertIsNone(hostenv.skip_reason(0, b"SKIP: no WSL\n"))
        self.assertIsNone(hostenv.skip_reason(77, b"SKIP: part\nLINUX PASS\n"))

    def test_no_wsl_setting(self):
        with mock.patch.dict(os.environ, NO_WSL), mock.patch.object(hostenv, "WINDOWS", True):
            r = hostenv._probe_linux_runner()
        self.assertFalse(r)
        self.assertEqual(r.reason, "wsl.exe not found")
        self.assertRaises(hostenv.NoLinuxRunner, r.command, "x")

    def test_wsl_without_distribution_gives_its_reason(self):
        base = Path(tempfile.mkdtemp(prefix="hostenv-"))
        self.addCleanup(shutil.rmtree, str(base), True)
        fake = base / "wsl.py"
        fake.write_text("import sys\n"
                        "sys.stdout.buffer.write('There is no distribution.\\r\\n'.encode('utf-16-le'))\n"
                        "sys.exit(1)\n", encoding="utf-8", newline="\n")
        env = {hostenv.WSL_ENV: str(fake), hostenv.DISTRO_ENV: "nope"}
        with mock.patch.dict(os.environ, env), mock.patch.object(hostenv, "WINDOWS", True):
            r = hostenv._probe_linux_runner()
        self.assertFalse(r)
        self.assertIn("no usable WSL distribution", r.reason)
        self.assertIn("nope", r.reason)
        self.assertIn("There is no distribution.", r.reason)

    def test_completion_marker(self):
        r = hostenv.LinuxRunner("wsl", wsl=["wsl.exe"])
        tok = "ab" * 16
        mark = lambda what: b"\x01AXRUN " + tok.encode() + b" " + what + b"\n"
        self.assertEqual(r.decode(tok, 139, b"e" + mark(b"S 11")), (-11, b"e", None))
        self.assertEqual(r.decode(tok, 11, mark(b"X 11")), (11, b"", None))          # exit(11) stays 11
        self.assertEqual(r.decode(tok, 3, b"a" + mark(b"X 3") + b"late"), (3, b"alate", None))
        self.assertEqual(r.decode(tok, 127, mark(b"E no such file")), (127, b"", "no such file"))
        forged = b"\x01AXRUN " + b"0" * 32 + b" X 0\n"
        self.assertEqual(r.decode(tok, 0, forged + mark(b"X 0")), (0, forged, None))
        for rc, err in ((1, b""), (0, b""), (0, forged), (1, mark(b"X 0")), (0, mark(b"S 11")), (0, mark(b"X")),
                        (0, mark(b"X 0")[:-1]), (0, mark(b"Z 0"))):
            self.assertIn("the Linux runner failed", r.decode(tok, rc, err)[2] or "", (rc, err))

    @on_windows
    def test_every_run_has_its_own_token(self):
        r = hostenv.LinuxRunner("wsl", wsl=["wsl.exe"])
        r._mounts["c"] = "/mnt/c/"
        a, b = r.command("C:/x", timeout=1), r.command("C:/x", timeout=1)
        self.assertNotEqual(a[2], b[2])
        self.assertIn(a[2], a[0])


# A wsl.exe that passes the probe; FAULT says how it then treats a program start.
FAKE_WSL = r"""
import os, sys
a = sys.argv[1:]
if "wslpath" in a:
    print("/mnt/c/")
    sys.exit(0)
i = a.index("-c")
if len(a) == i + 2:
    print("x86_64")
    sys.exit(0)
token, out = a[i + 2], sys.stdout.buffer
def marker(text, tok=token):
    sys.stderr.buffer.write(b"\x01AXRUN " + tok.encode() + b" " + text + b"\n")
FAULT
"""

FAULTS = {
    "good": 'marker(b"X 0"); sys.exit(0)',
    "silent_success": "sys.exit(0)",
    "died_midway": 'out.write(b"hi\\n"); out.flush(); sys.exit(1)',
    "old_token": 'marker(b"X 0", "0" * 32); sys.exit(0)',
    "status_differs": 'marker(b"X 0"); sys.exit(1)',
    "cut_off": 'sys.stderr.buffer.write(b"\\x01AXRUN " + token.encode() + b" X 0"); sys.exit(0)',
}


@on_windows
class FakeWslTests(Scratch):
    def run_with(self, fault, *expect):
        fake = self.base / "fake_wsl.py"
        fake.write_text(FAKE_WSL.replace("FAULT", FAULTS[fault]), encoding="utf-8", newline="\n")
        self.put("run/t.ax", src("exit 0", extra=expect))
        return self.run_axtest(env={hostenv.WSL_ENV: str(fake)})["run/t.ax [native]"]

    def test_the_fake_follows_the_protocol(self):
        self.assertEqual(self.run_with("good", "exit: 0")[0], "PASS")

    def test_no_proof_means_fail(self):
        for fault in sorted(set(FAULTS) - {"good"}):
            for expect in (("exit: 0",), ("exit: 1",), ("exit: 1", "stdout: hi\\n")):
                state, message = self.run_with(fault, *expect)
                self.assertEqual(state, "FAIL", (fault, expect, message))
                self.assertIn("the Linux runner failed", message)


class ProcessTests(unittest.TestCase):
    def test_peak_and_exit_state(self):
        p = hostenv.Popen([sys.executable, "-c", "x = bytearray(60 * 1024 * 1024); raise SystemExit(5)"])
        p.communicate(timeout=60)
        self.assertEqual(p.returncode, 5)
        self.assertGreater(hostenv.peak_bytes(p), 50 * 1024 * 1024)

    @on_posix
    def test_ignored_sigchld_does_not_hide_the_status(self):
        child = ("import sys; sys.path.insert(0, %r); import hostenv; "
                 "p = hostenv.Popen([sys.executable, '-c', 'raise SystemExit(5)']); p.wait(); print(p.returncode)"
                 % str(TOOLS))
        parent = ("import os, signal, sys; signal.signal(signal.SIGCHLD, signal.SIG_IGN); "
                  "os.execv(sys.executable, [sys.executable, '-c', sys.argv[1]])")
        r = hostenv.subprocess.run([sys.executable, "-c", parent, child], stdout=hostenv.subprocess.PIPE, timeout=60)
        self.assertEqual(r.stdout.strip(), b"5")

    @on_posix
    def test_death_by_signal(self):
        p = hostenv.Popen([sys.executable, "-c", "import os; os.kill(os.getpid(), 9)"])
        p.communicate(timeout=60)
        self.assertEqual(p.returncode, -9)

    @on_posix
    def test_python_means_the_running_interpreter(self):
        env = hostenv.python_path_env({"PATH": "/nonexistent"})
        found = shutil.which("python", path=env["PATH"])
        self.assertIsNotNone(found)
        p = hostenv.subprocess.run([found, "-c", "import sys; print(sys.executable)"], stdout=hostenv.subprocess.PIPE)
        self.assertEqual(p.stdout.decode().strip(), sys.executable)

    @needs_runner
    def test_run_target_program(self):
        base = Path(tempfile.mkdtemp(prefix="hostenv run "))
        self.addCleanup(shutil.rmtree, str(base), True)
        script = base / "p"
        script.write_bytes(b'#!/bin/sh\nprintf "%s|%s|" "$1" "$V"; cat; echo oops >&2; exit 3\n')
        os.chmod(str(script), 0o755)
        r = hostenv.run_target_program(LINUX, script, ["a $b 'c'"], env={"V": 'xin chào $HOME'}, stdin=b"in\r\n",
                                       cwd=base, timeout=60)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(r.stdout, "a $b 'c'|xin chào $HOME|in\r\n".encode("utf-8"))
        self.assertEqual(r.stderr, b"oops\n")
        script.write_bytes(b"#!/bin/sh\nkill -SEGV $$\n")
        self.assertEqual(hostenv.run_target_program(LINUX, script, timeout=60).returncode, -11)


class RunnerTests(Scratch):
    @needs_runner
    def test_hostile_programs(self):
        imitation = "printf '\\001AXRUN 00000000000000000000000000000000 X 0\\n' >&2"
        self.put("run/imitate.ax", src("sh " + imitation + "; exit 1", extra=("exit: 0",)))
        self.put("run/imitate_text.ax", src(
            "sh " + imitation, extra=("stderr: \\x01AXRUN 00000000000000000000000000000000 X 0\\n",)))
        self.put("run/closes.ax", src("sh exec 0<&- 1>&- 2>&-; exit 9", extra=("exit: 9",)))
        self.put("run/no_newline.ax", src("sh printf out; printf err >&2", extra=("stdout: out", "stderr: err")))
        self.put("run/large.ax", src("sh head -c 3000000 /dev/zero; head -c 3000000 /dev/zero >&2; exit 2",
                                     extra=("exit: 2", "timeout: 60")))
        self.put("run/late.ax", src("sh (sleep 1; printf late >&2) & printf early >&2",
                                    extra=("stderr: earlylate", "timeout: 30")))
        res = self.run_axtest()
        self.assertEqual(res["run/imitate.ax [native]"][0], "FAIL", res)
        self.assertIn("exit code 1, expected 0", res["run/imitate.ax [native]"][1])
        for name in ("imitate_text", "closes", "no_newline", "large", "late"):
            self.assertEqual(res["run/%s.ax [native]" % name][0], "PASS", res)

    @on_windows
    @needs_runner
    def test_program_that_kills_the_wrapper_is_not_a_pass(self):
        self.put("run/k.ax", src("sh kill -9 $PPID; exit 0", extra=("exit: 9",)))
        state, message = self.run_axtest()["run/k.ax [native]"]
        self.assertEqual(state, "FAIL", message)
        self.assertIn("no valid completion marker", message)

    @needs_runner
    def test_program_that_cannot_start_raises(self):
        base = Path(tempfile.mkdtemp(prefix="hostenv-"))
        self.addCleanup(shutil.rmtree, str(base), True)
        self.assertRaises(OSError, hostenv.run_target_program, LINUX, base / "absent", timeout=60)
        bad = base / "bad"
        bad.write_bytes(b"#!/no/such/interpreter\n")
        os.chmod(str(bad), 0o755)
        self.assertRaises(OSError, hostenv.run_target_program, LINUX, bad, timeout=60)

    @needs_runner
    def test_elf_fixture_pass_and_both_failures(self):
        ok = ("out Xin chào thế giới\\n", "exit 7")
        want = ("exit: 7", "stdout: Xin chào thế giới\\n")
        self.put("run/ok.ax", src(*ok, extra=want))
        self.put("run/bad_out.ax", src(*ok, extra=("exit: 7", "stdout: Xin chào\\n")))
        self.put("run/bad_exit.ax", src(*ok, extra=("exit: 8", "stdout: Xin chào thế giới\\n")))
        res = self.run_axtest()
        self.assertEqual(res["run/ok.ax [native]"][0], "PASS", res)
        self.assertEqual(res["run/bad_out.ax [native]"][0], "FAIL", res)
        self.assertIn("stdout differs", res["run/bad_out.ax [native]"][1])
        self.assertEqual(res["run/bad_exit.ax [native]"][0], "FAIL", res)
        self.assertIn("exit code 7, expected 8", res["run/bad_exit.ax [native]"][1])
        self.assertEqual(self.rc, 1)

    @needs_runner
    def test_args_env_stdin_and_crash(self):
        self.put("run/io.ax", src('sh printf "%s,%s," "$1" "$NAME"; cat',
                                  extra=("args: 'x y'", "env: NAME=a b", "stdin: z\\n",
                                         "stdout: x y,a b,z\\n")))
        self.put("run/segv.ax", src("sh kill -SEGV $$", extra=("exit: 0",)))
        self.put("run/eleven.ax", src("sh exit 11", extra=("exit: 11",)))
        self.put("run/slow.ax", src("sh sleep 30", extra=("timeout: 3",)))
        res = self.run_axtest()
        self.assertEqual(res["run/io.ax [native]"][0], "PASS", res)
        self.assertEqual(res["run/segv.ax [native]"][0], "CRASH", res)
        self.assertEqual(res["run/eleven.ax [native]"][0], "PASS", res)
        self.assertEqual(res["run/slow.ax [native]"][0], "TIMEOUT", res)

    @needs_runner
    def test_diff_compares_interp_with_linux(self):
        self.put("diff/d.ax", "// test: diff\n// target: %s\n//@ out same\n//@ out-if native-only no\n//@ exit 4\n" % LINUX)
        res = self.run_axtest()
        self.assertEqual(res["diff/d.ax [diff]"][0], "PASS", res)

    @needs_runner
    def test_linux_results_are_not_cached(self):
        self.put("run/ok.ax", src("exit 7", extra=("exit: 7",)))
        self.run_axtest()
        self.run_axtest()
        self.assertEqual(self.doc["cache"]["cached"], 0)
        self.assertEqual(self.doc["cache"]["uncacheable"], 1)

    def test_without_a_runner_it_is_skip_never_pass(self):
        if not hostenv.WINDOWS:
            self.skipTest("a Linux host always has its runner")
        self.put("run/ok.ax", src("exit 7", extra=("exit: 7",)))
        self.put("run/both.ax", "// test: run\n// target: %s\n// exit: 7\n//@ exit 7\n" % LINUX)
        self.put("diff/d.ax", "// test: diff\n// target: %s\n//@ exit 0\n" % LINUX)
        self.put("unit/g.test", "cmd: python -c \"raise SystemExit(1)\"\nskip-unless: runner linux\n")
        res = self.run_axtest(env=NO_WSL)
        for key in ("run/ok.ax [native]", "run/both.ax [native]", "diff/d.ax [diff]", "unit/g.test"):
            self.assertEqual(res[key][0], "SKIP", res)
            self.assertIn("no Linux runner (wsl.exe not found)", res[key][1])
        self.assertEqual(res["run/both.ax [interp]"][0], "PASS", res)
        self.assertEqual(self.rc, 0)

    @needs_runner
    def test_skip_unless_runner_linux_runs_when_there_is_one(self):
        self.put("unit/g.test", "cmd: python -c \"raise SystemExit(0)\"\nskip-unless: runner linux\n")
        self.assertEqual(self.run_axtest()["unit/g.test"][0], "PASS")

    def test_unknown_runner_name_is_an_error(self):
        self.put("unit/g.test", "cmd: python -c \"pass\"\nskip-unless: runner amiga\n")
        self.assertEqual(self.run_axtest()["unit/g.test [directives]"][0], "FAIL")

    def test_oracle_skip(self):
        self.put("o/s.py", "import sys\nsys.path.insert(0, %r)\nimport hostenv\nprint('structure ok')\n"
                           "hostenv.skip('no Linux\\nrunner')\n" % str(TOOLS))
        self.put("o/skip.test", "cmd: python {test_dir}/s.py\nstdout: whatever\n")
        self.put("o/plain77.test", "cmd: python -c \"raise SystemExit(77)\"\n")
        self.put("o/wants77.test", "cmd: python {test_dir}/s.py\nexit: 77\nstdout-contains: SKIP: no Linux runner\n")
        res = self.run_axtest()
        self.assertEqual(res["o/skip.test"], ("SKIP", "no Linux runner"), res)
        self.assertEqual(res["o/plain77.test"][0], "FAIL", res)
        self.assertEqual(res["o/wants77.test"][0], "PASS", res)

    def test_oracle_can_start_python(self):
        self.put("o/s.py", "import subprocess\nsubprocess.run(['python', '-c', 'print(1)'], check=True)\n")
        self.put("o/p.test", "cmd: python {test_dir}/s.py\nstdout-contains: 1\n")
        self.assertEqual(self.run_axtest()["o/p.test"][0], "PASS")

    @on_posix
    def test_windows_target_is_skip_on_linux(self):
        self.put("run/w.ax", "// test: run\n// modes: native\n// target: x86_64-windows\n//@ exit 0\n")
        self.assertEqual(self.run_axtest()["run/w.ax [native]"], ("SKIP", "no Windows runner"))


if __name__ == "__main__":
    unittest.main()
