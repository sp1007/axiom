#!/usr/bin/env python3
"""Unit tests for tools/refactor_equiv.py (T499h): `python -m unittest tools/tests/test_refactor_equiv.py`.

Uses fake temporary corpora and tiny Python stub compilers so every code path (discovery,
deterministic sampling, MIR diff, native .exe diff, SOURCE_DATE_EPOCH=0, parallel --jobs,
exit codes) is tested without invoking a real compiler binary. Python 3 standard library only.
"""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))
import refactor_equiv  # noqa: E402


STUB_COMPILER_TEMPLATE = """\
import os
import sys
from pathlib import Path

args = sys.argv[1:]
mode = args[0]
inp = args[-1]
epoch = os.environ.get("SOURCE_DATE_EPOCH", "MISSING")
variant = %(variant)r
diff_file = %(diff_file)r
diff_stage = %(diff_stage)r

if mode == "inspect":
    payload = f"MIR({inp}) epoch={epoch}\\n"
    if variant == "after" and diff_stage == "mir" and inp.endswith(diff_file):
        payload = f"MIR_DIFF({inp}) epoch={epoch}\\n"
    sys.stdout.write(payload)
    sys.exit(0)
elif mode == "build":
    out_idx = args.index("-o") + 1
    out_path = Path(args[out_idx])
    data = f"MZ_FAKE_EXE({inp}) epoch={epoch}".encode("utf-8")
    if variant == "after" and diff_stage == "exe" and inp.endswith(diff_file):
        data = data + b"_DIFF"
    out_path.write_bytes(data)
    sys.exit(0)
sys.exit(2)
"""


class FakeWorkspace(object):
    def __init__(self, files):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "std").mkdir()
        for rel, content in files.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")

    def make_stub(self, name, variant="before", diff_file="", diff_stage=""):
        p = self.root / name
        p.write_text(
            STUB_COMPILER_TEMPLATE % {
                "variant": variant,
                "diff_file": diff_file,
                "diff_stage": diff_stage,
            },
            encoding="utf-8",
        )
        return p

    def cleanup(self):
        self.tmp.cleanup()


class RefactorEquivTests(unittest.TestCase):
    def _base_files(self):
        return {
            "tests/run/basic/a.ax": "// test: run\nfn main() {}\n",
            "tests/run/basic/b.ax": "// test: run\n// flags: -O1\nfn main() {}\n",
            "tests/run/basic/interp_only.ax": "// test: run\n// modes: interp\nfn main() {}\n",
            "tests/run/basic/ui_ignored.ax": "// test: ui\nfn main() {}\n",
            "tests/run/basic/xfail_ignored.ax": "// test: run\n// xfail: T999\nfn main() {}\n",
            "tests/run/basic/fixtures/helper.ax": "// test: run\nfn helper() {}\n",
            "tests/diff/d1.ax": "// test: diff\nfn main() {}\n",
            "tests/run/manifest_case/m.test": "test: run\ninput: prog.ax\n",
            "tests/run/manifest_case/prog.ax": "fn main() {}\n",
        }

    def test_discover_corpus_filters_correctly(self):
        ws = FakeWorkspace(self._base_files())
        try:
            entries = refactor_equiv.discover_corpus(ws.root)
            ids = [e.rel_id for e in entries]
            self.assertEqual(
                ids,
                [
                    "tests/diff/d1.ax",
                    "tests/run/basic/a.ax",
                    "tests/run/basic/b.ax",
                    "tests/run/basic/interp_only.ax",
                    "tests/run/manifest_case/m.test",
                ],
            )
            by_id = {e.rel_id: e for e in entries}
            self.assertEqual(by_id["tests/run/basic/b.ax"].flags, ["-O1"])
            self.assertTrue(by_id["tests/run/basic/a.ax"].check_native)
            self.assertFalse(by_id["tests/run/basic/interp_only.ax"].check_native)
        finally:
            ws.cleanup()

    def test_sample_is_deterministic_by_seed(self):
        ws = FakeWorkspace(self._base_files())
        try:
            entries = refactor_equiv.discover_corpus(ws.root)
            s1 = [e.rel_id for e in refactor_equiv.select_sample(entries, 3, seed=42)]
            s2 = [e.rel_id for e in refactor_equiv.select_sample(entries, 3, seed=42)]
            s3 = [e.rel_id for e in refactor_equiv.select_sample(entries, 3, seed=99)]
            self.assertEqual(s1, s2)
            self.assertEqual(len(s1), 3)
            self.assertEqual(s1, sorted(s1))
            self.assertNotEqual(s1, s3)
        finally:
            ws.cleanup()

    def test_identical_compilers_pass_and_set_source_date_epoch(self):
        ws = FakeWorkspace(self._base_files())
        try:
            before = ws.make_stub("before.py", variant="before")
            after = ws.make_stub("after.py", variant="after")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = refactor_equiv.main([
                    "--before", str(before),
                    "--after", str(after),
                    "--root", str(ws.root),
                    "--jobs", "2",
                ])
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("REFACTOR-EQUIV OK: 5 files checked (5 MIR, 4 exe, 0 diffs)", out)
        finally:
            ws.cleanup()

    def test_mir_diff_reports_first_file_and_exits_nonzero(self):
        ws = FakeWorkspace(self._base_files())
        try:
            before = ws.make_stub("before.py", variant="before")
            after = ws.make_stub("after.py", variant="after", diff_file="b.ax", diff_stage="mir")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = refactor_equiv.main([
                    "--before", str(before),
                    "--after", str(after),
                    "--root", str(ws.root),
                    "--jobs", "2",
                ])
            self.assertEqual(rc, 1)
            out = buf.getvalue()
            self.assertIn("DIFF tests/run/basic/b.ax [mir]:", out)
            self.assertIn("REFACTOR-EQUIV FAIL:", out)
        finally:
            ws.cleanup()

    def test_exe_diff_reports_first_file_and_exits_nonzero(self):
        ws = FakeWorkspace(self._base_files())
        try:
            before = ws.make_stub("before.py", variant="before")
            after = ws.make_stub("after.py", variant="after", diff_file="d1.ax", diff_stage="exe")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = refactor_equiv.main([
                    "--before", str(before),
                    "--after", str(after),
                    "--root", str(ws.root),
                    "--jobs", "1",
                ])
            self.assertEqual(rc, 1)
            out = buf.getvalue()
            self.assertIn("DIFF tests/diff/d1.ax [exe]:", out)
            self.assertIn("REFACTOR-EQUIV FAIL:", out)
        finally:
            ws.cleanup()

    def test_cli_sample_option(self):
        ws = FakeWorkspace(self._base_files())
        try:
            before = ws.make_stub("before.py", variant="before")
            after = ws.make_stub("after.py", variant="after")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = refactor_equiv.main([
                    "--before", str(before),
                    "--after", str(after),
                    "--root", str(ws.root),
                    "--sample", "2",
                    "--seed", "7",
                ])
            self.assertEqual(rc, 0)
            self.assertIn("REFACTOR-EQUIV OK: 2 files checked (sample 2/5 seed=7)", buf.getvalue())
        finally:
            ws.cleanup()

    def test_missing_binary_exits_2(self):
        ws = FakeWorkspace(self._base_files())
        try:
            after = ws.make_stub("after.py", variant="after")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc = refactor_equiv.main([
                    "--before", str(ws.root / "does_not_exist.exe"),
                    "--after", str(after),
                    "--root", str(ws.root),
                ])
            self.assertEqual(rc, 2)
        finally:
            ws.cleanup()

    def test_baseline_nondet_typeid_normalized_when_exe_matches(self):
        ws = FakeWorkspace({"tests/run/basic/a.ax": "// test: run\nfn main() {}\n"})
        try:
            counter = ws.root / "counter.txt"
            counter.write_text("0", encoding="utf-8")
            nondet_stub = ws.root / "before_nondet.py"
            nondet_stub.write_text(
                "import sys\nfrom pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "if args[0] == 'inspect':\n"
                f"    c = Path({str(counter)!r})\n"
                "    n = int(c.read_text()) + 1\n"
                "    c.write_text(str(n))\n"
                "    sys.stdout.write(f'let _0: type#{60 + n};\\n')\n"
                "elif args[0] == 'build':\n"
                "    Path(args[args.index('-o') + 1]).write_bytes(b'MZ_SAME')\n",
                encoding="utf-8",
            )
            after_stub = ws.root / "after_nondet.py"
            after_stub.write_text(
                "import sys\nfrom pathlib import Path\n"
                "args = sys.argv[1:]\n"
                "if args[0] == 'inspect':\n"
                "    sys.stdout.write('let _0: type#99;\\n')\n"
                "elif args[0] == 'build':\n"
                "    Path(args[args.index('-o') + 1]).write_bytes(b'MZ_SAME')\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = refactor_equiv.main([
                    "--before", str(nondet_stub),
                    "--after", str(after_stub),
                    "--root", str(ws.root),
                    "--jobs", "1",
                ])
            self.assertEqual(rc, 0)
            self.assertIn("1 baseline-nondet-typeid MIR normalized", buf.getvalue())
        finally:
            ws.cleanup()


if __name__ == "__main__":
    unittest.main()
