"""Self-tests of the memgate wiring (T781): tools/taskgate.py runs it for compiler/std change sets, fullrun.py
`plan` / `memgate` / `finish --clean`. Python 3 standard library only."""

import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2]
REPO = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import taskgate  # noqa: E402

FULLRUN = REPO / ".claude" / "skills" / "axiom-tasks" / "scripts" / "fullrun.py"


def load_fullrun():
    spec = importlib.util.spec_from_file_location("fullrun_under_test", str(FULLRUN))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


STUB_MEMGATE = '''
import json, sys
args = sys.argv[1:]
mode = open(__file__ + ".mode").read().strip()
jo = args[args.index("--json-out") + 1]
rows = [{"id": "b1_hello_O1", "status": "PASS" if mode == "pass" else "FAIL", "problems": [] if mode == "pass" else ["x"]}]
json.dump({"rows": rows, "milestone": "M0", "exit": 0 if mode == "pass" else 1}, open(jo, "w"))
print("### memgate stub corpus small")
print("MEMGATE %s (1 workload(s))" % mode.upper())
sys.exit(0 if mode == "pass" else (1 if mode == "fail" else 2))
'''


class TaskgateWiring(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="memgate-tg-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.script = self.tmp / "tools" / "memgate.py"
        self.script.parent.mkdir()
        self.script.write_text(STUB_MEMGATE, encoding="utf-8")
        mem = self.tmp / "tests" / "perf" / "memory"
        mem.mkdir(parents=True)
        (mem / "corpus.json").write_text("{}", encoding="utf-8")
        (mem / "baseline.json").write_text("{}", encoding="utf-8")
        self.opts = Namespace(memgate_script=None, compiler=str(self.tmp / "axiomc2.exe"))

    def mode(self, m):
        Path(str(self.script) + ".mode").write_text(m, encoding="utf-8")

    def test_applies_only_for_compiler_or_std_changes(self):
        self.assertTrue(taskgate.memgate_applies(["compiler/mir/x.ax"]))
        self.assertTrue(taskgate.memgate_applies(["README.md", "std/core/a.ax"]))
        self.assertFalse(taskgate.memgate_applies(["tools/x.py", "tests/run/a.ax", "stdx/a.ax", "docs/compiler/a"]))
        self.assertFalse(taskgate.memgate_applies([]))

    def test_not_run_for_other_change_sets(self):
        r = taskgate.run_memgate(self.tmp, self.opts, ["tools/x.py"])
        self.assertFalse(r["ran"])
        self.assertIn("neither compiler/ nor std/", r["reason"])
        self.assertIn("memgate: not run", "\n".join(taskgate.markdown_memgate_lines(r)))

    def test_not_run_without_a_baseline(self):
        (self.tmp / "tests" / "perf" / "memory" / "baseline.json").unlink()
        self.mode("pass")
        r = taskgate.run_memgate(self.tmp, self.opts, ["compiler/mir/x.ax"])
        self.assertFalse(r["ran"])
        self.assertTrue(r["applies"])

    def test_pass_and_fail_and_error(self):
        self.mode("pass")
        r = taskgate.run_memgate(self.tmp, self.opts, ["compiler/mir/x.ax"])
        self.assertTrue(r["ran"])
        self.assertEqual((r["exit"], r["rows"][0]["status"]), (0, "PASS"))
        self.assertIn("MEMGATE PASS", r["markdown"])
        self.assertEqual(r["milestone"], "M0")
        self.mode("fail")
        r = taskgate.run_memgate(self.tmp, self.opts, ["std/a.ax"])
        self.assertEqual((r["exit"], r["rows"][0]["status"]), (1, "FAIL"))
        lines = "\n".join(taskgate.markdown_memgate_lines(r))
        self.assertIn("memgate: FAIL", lines)
        self.assertIn("MEMGATE FAIL", lines)
        self.mode("error")
        r = taskgate.run_memgate(self.tmp, self.opts, ["std/a.ax"])
        self.assertEqual(r["exit"], 2)
        self.assertIn("exited 2", r["reason"])


class FullrunWiring(unittest.TestCase):
    def setUp(self):
        self.fr = load_fullrun()
        self.tmp = Path(tempfile.mkdtemp(prefix="memgate-fr-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.fr.STATE = str(self.tmp / "state.json")
        self.state = {"last_full_commit": "HEAD", "threshold": 25, "running": None, "runs_started": 0}
        self.fr.git = lambda *a: "deadbeefcafe0000" if a[0] == "rev-parse" else ""
        self.fr.accepted_since = lambda st: ("HEAD", 3, [])

    def write(self):
        Path(self.fr.STATE).write_text(json.dumps(self.state), encoding="utf-8")

    def call(self, *args):
        old = sys.argv
        sys.argv = ["fullrun.py", *args]
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err):
                rc = self.fr.main()
        finally:
            sys.argv = old
        return rc, out.getvalue(), err.getvalue()

    def load(self):
        return json.loads(Path(self.fr.STATE).read_text(encoding="utf-8"))

    def test_plan_lists_memgate_and_records_nothing(self):
        self.write()
        before = Path(self.fr.STATE).read_bytes()
        rc, out, _ = self.call("plan")
        self.assertEqual(rc, 0)
        self.assertIn("memgate --build-log", out)
        self.assertIn("tools/memgate.py --corpus full", out)
        self.assertIn("tier non-selfhost", out)
        self.assertEqual(Path(self.fr.STATE).read_bytes(), before)
        rc, out, _ = self.call("plan", "--full")
        self.assertIn("tier full-nocache", out)
        self.assertIn("--no-cache", out)
        self.assertIn("memgate --build-log", out)

    def test_start_marks_the_sweep_as_needing_memgate(self):
        self.write()
        self.assertEqual(self.call("start")[0], 0)
        self.assertTrue(self.load()["running"]["memgate_required"])

    def test_finish_clean_refused_without_memgate_then_allowed(self):
        self.state["running"] = {"n": 5, "mode": "non-selfhost", "commit": "c0ffee", "memgate_required": True}
        self.write()
        rc, _, err = self.call("finish", "--clean")
        self.assertEqual(rc, 1)
        self.assertIn("memgate was not run", err)
        self.assertIsNotNone(self.load()["running"])
        self.state["running"]["memgate"] = {"exit": 1, "failing": ["b3_intrinsic_ops_O1"]}
        self.write()
        rc, _, err = self.call("finish", "--clean")
        self.assertEqual(rc, 1)
        self.assertIn("b3_intrinsic_ops_O1", err)
        self.state["running"]["memgate"] = {"exit": 0, "failing": []}
        self.write()
        rc, out, _ = self.call("finish", "--clean")
        self.assertEqual(rc, 0)
        st = self.load()
        self.assertIsNone(st["running"])
        self.assertEqual(st["last_full_commit"], "c0ffee")

    def test_finish_without_clean_and_old_sweeps_are_unaffected(self):
        self.state["running"] = {"n": 5, "mode": "non-selfhost", "commit": "c0ffee", "memgate_required": True}
        self.write()
        self.assertEqual(self.call("finish")[0], 0)                      # regressions found: no reference move
        self.state["running"] = {"n": 6, "mode": "non-selfhost", "commit": "abc"}   # started before T781
        self.write()
        self.assertEqual(self.call("finish", "--clean")[0], 0)

    def test_skip_memgate_is_logged(self):
        self.state["running"] = {"n": 7, "mode": "full-nocache", "commit": "abc", "memgate_required": True}
        self.write()
        self.assertEqual(self.call("finish", "--clean", "--skip-memgate")[0], 0)

    def test_memgate_subcommand_records_the_result(self):
        root = self.tmp / "root"
        (root / "tools").mkdir(parents=True)
        (root / "tools" / "memgate.py").write_text(
            "import json, sys\n"
            "jo = sys.argv[sys.argv.index('--json-out') + 1]\n"
            "assert sys.argv[sys.argv.index('--corpus') + 1] == 'full'\n"
            "assert '--build-log' in sys.argv\n"
            "json.dump({'rows': [{'id': 'b5', 'status': 'FAIL'}], 'milestone': 'M0'}, open(jo, 'w'))\n"
            "sys.exit(1)\n", encoding="utf-8")
        self.state["running"] = {"n": 8, "mode": "non-selfhost", "commit": "abc", "memgate_required": True}
        self.write()
        rc, _, _ = self.call("memgate", "--root", str(root), "--build-log", str(self.tmp / "x.log"))
        self.assertEqual(rc, 1)
        mg = self.load()["running"]["memgate"]
        self.assertEqual((mg["exit"], mg["failing"], mg["milestone"]), (1, ["b5"], "M0"))
        rc, _, err = self.call("memgate", "--root", str(root))
        self.assertEqual(rc, 2)
        self.assertIn("--build-log", err)


if __name__ == "__main__":
    unittest.main()
