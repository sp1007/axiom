"""QA adversarial tests of the Linux-program support of axtest (T651c gate).

Uses the real runner and the stub compiler of tools/tests/axtest. A fake `wsl.exe` (a .py file named by AXIOM_WSL)
tests the route through WSL on every host that takes it (Windows); the matrix of real programs needs a Linux runner.
"""

import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "tests" / "axtest"))
import hostenv  # noqa: E402
import test_axtest  # noqa: E402

LINUX = "x86_64-linux"

# The probe succeeds, then every program start fails as wsl.exe fails: its message, and the given exit status.
BROKEN_AFTER_PROBE = r"""
import sys
a = sys.argv[1:]
if "-c" in a and "platform" in a[a.index("-c") + 1]:
    print("x86_64")
    sys.exit(0)
if "wslpath" in a:
    print("/mnt/c/")
    sys.exit(0)
sys.stderr.write("<3>WSL ERROR: CreateProcessCommon: execvpe(python3) failed: No such file or directory\n")
sys.exit(%d)
"""


def linux_run(*ops, expect=()):
    head = ["// test: run", "// modes: native", "// target: " + LINUX] + ["// " + e for e in expect]
    return "\n".join(head + ["//@ sh " + o for o in ops]) + "\n"


@unittest.skipUnless(hostenv.WINDOWS, "WSL is the Windows route")
class BrokenRunnerTests(test_axtest.Case):
    def test_program_that_never_started_is_not_a_pass(self):
        """wsl.exe itself exits 1 (as it does when the exec inside the distribution fails): a test that expects
        exit status 1 must not pass, because its program never ran."""
        fake = self.base / "fake_wsl.py"
        fake.write_text(BROKEN_AFTER_PROBE % 1, encoding="utf-8", newline="\n")
        self.put("run/e1.ax", linux_run("exit 1", expect=["exit: 1"]))
        res = self.run_axtest(env={hostenv.WSL_ENV: str(fake)})
        self.assertNotEqual(self.state(res, "run/e1.ax [native]"), "PASS", res)


@unittest.skipUnless(hostenv.linux_runner(), "no Linux runner: " + hostenv.linux_runner().reason)
class VerdictMatrixTests(test_axtest.Case):
    def test_no_wrong_program_passes(self):
        ok = ["stdout: hi\\n"]
        wrong = {
            "exit77": (ok, ["echo hi", "exit 77"], "FAIL"),
            "skip_marker": (ok, ["echo 'SKIP: nope'", "exit 77"], "FAIL"),
            "empty": (ok, ["exit 0"], "FAIL"),
            "kill9": ([], ["kill -9 $$"], "CRASH"),
            "segv_for_11": (["exit: 11"], ["kill -SEGV $$"], "CRASH"),
            "segv_for_139": (["exit: 139"], ["kill -SEGV $$"], "CRASH"),
            "exit255_for_254": (["exit: 254"], ["exit 255"], "FAIL"),
            "stderr": (["stderr: e\\n"], ["echo f >&2"], "FAIL"),
        }
        for name, (expect, ops, _state) in wrong.items():
            self.put("run/%s.ax" % name, linux_run(*ops, expect=expect))
        self.put("run/control.ax", linux_run("exit 200", expect=["exit: 200"]))
        res = self.run_axtest()
        for name, (_expect, _ops, state) in wrong.items():
            self.assertEqual(self.state(res, "run/%s.ax [native]" % name), state, name)
        self.assertEqual(self.state(res, "run/control.ax [native]"), "PASS", res)


if __name__ == "__main__":
    unittest.main()
