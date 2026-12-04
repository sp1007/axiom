#!/usr/bin/env python3
"""Unit tests for tools/gen_selfhost_bundles.py (T499n)."""
import os
import sys
import tempfile
import unittest

TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import gen_selfhost_bundles as gsb  # noqa: E402


GEN_TEMPLATE = '''#!/usr/bin/env python3
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tests", "selfhost", "demo", "bundle.ax")

def main(argv):
    # Prove generator never sees its own previous output in write mode
    if "--check" not in argv and os.path.exists(OUT):
        sys.stderr.write("ERROR: previous output still exists!\\n")
        return 1
    src = open(os.path.join(ROOT, "compiler", "a.ax"), encoding="utf-8").read()
    std = open(os.path.join(ROOT, "std", "s.ax"), encoding="utf-8").read()
    data = "// generated\\n" + src + std
    if "--check" in argv:
        ok = os.path.exists(OUT) and open(OUT, encoding="utf-8", newline="").read() == data
        print("bundle.ax " + ("up to date" if ok else "DIFFERS"))
        return 0 if ok else 1
    with open(OUT, "w", encoding="utf-8", newline="\\n") as fh:
        fh.write(data)
    print("wrote tests/selfhost/demo/bundle.ax")
    return 0

sys.exit(main(sys.argv[1:]))
'''


def _write(root, rel, content):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    return p


class TestGenSelfhostBundles(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="test-gsb-")
        self.root = self._tmp.name
        _write(self.root, "compiler/a.ax", "fn a() -> i32 { 1 }\n")
        _write(self.root, "std/s.ax", "fn s() -> i32 { 2 }\n")
        _write(self.root, "tests/selfhost/demo/gen_demo_tests.py", GEN_TEMPLATE)

    def tearDown(self):
        self._tmp.cleanup()

    def test_stamp_hit_and_stale_on_compiler_or_std_edit(self):
        r1 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r1.ok, r1.failure_text())
        self.assertFalse(r1.skipped)
        self.assertEqual(r1.outputs, ["tests/selfhost/demo/bundle.ax"])
        self.assertTrue(os.path.isfile(os.path.join(self.root, *gsb.STAMP.split("/"))))
        self.assertTrue(os.path.isfile(os.path.join(self.root, *gsb.MANIFEST.split("/"))))

        # Second call with unchanged tree must be a stamp hit
        r2 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r2.ok)
        self.assertTrue(r2.skipped)

        # Editing compiler/a.ax invalidates stamp
        _write(self.root, "compiler/a.ax", "fn a() -> i32 { 99 }\n")
        self.assertFalse(gsb.is_stamp_fresh(self.root))
        r3 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r3.ok, r3.failure_text())
        self.assertFalse(r3.skipped)
        with open(os.path.join(self.root, "tests/selfhost/demo/bundle.ax"), encoding="utf-8") as fh:
            out_text = fh.read()
        self.assertIn("99", out_text)

        # Editing std/s.ax invalidates stamp
        _write(self.root, "std/s.ax", "fn s() -> i32 { 77 }\n")
        self.assertFalse(gsb.is_stamp_fresh(self.root))
        r4 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r4.ok)
        self.assertFalse(r4.skipped)

    def test_force_clean_and_missing_output(self):
        r1 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r1.ok)

        # --force regenerates even when stamp matches
        rf = gsb.ensure_bundles(self.root, jobs=1, force=True)
        self.assertTrue(rf.ok, rf.failure_text())
        self.assertFalse(rf.skipped)

        # Deleting a generated bundle invalidates stamp freshness
        os.remove(os.path.join(self.root, "tests/selfhost/demo/bundle.ax"))
        self.assertFalse(gsb.is_stamp_fresh(self.root))
        r2 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r2.ok)
        self.assertFalse(r2.skipped)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "tests/selfhost/demo/bundle.ax")))

        # --clean deletes generated files and stamp, preserves manifest
        removed = gsb.clean(self.root)
        self.assertEqual(removed, ["tests/selfhost/demo/bundle.ax"])
        self.assertFalse(os.path.exists(os.path.join(self.root, "tests/selfhost/demo/bundle.ax")))
        self.assertFalse(os.path.exists(os.path.join(self.root, *gsb.STAMP.split("/"))))
        self.assertTrue(os.path.exists(os.path.join(self.root, *gsb.MANIFEST.split("/"))))

    def test_check_temp_dir_compare(self):
        r1 = gsb.ensure_bundles(self.root, jobs=1)
        self.assertTrue(r1.ok)

        rc_ok = gsb.check(self.root, jobs=1)
        self.assertTrue(rc_ok.ok, rc_ok.failure_text())

        # Mutate bundle on disk -> --check must detect DIFFERS
        _write(self.root, "tests/selfhost/demo/bundle.ax", "// tampered\n")
        rc_bad = gsb.check(self.root, jobs=1)
        self.assertFalse(rc_bad.ok)
        self.assertIn("DIFFERS", rc_bad.failure_text())

        # Delete bundle on disk -> --check must detect MISSING
        os.remove(os.path.join(self.root, "tests/selfhost/demo/bundle.ax"))
        rc_miss = gsb.check(self.root, jobs=1)
        self.assertFalse(rc_miss.ok)
        self.assertIn("MISSING", rc_miss.failure_text())

    def test_empty_bundle_fails(self):
        empty_gen = '''#!/usr/bin/env python3
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "tests", "selfhost", "demo", "bundle.ax")
open(OUT, "w", encoding="utf-8").write("")
print("wrote tests/selfhost/demo/bundle.ax")
'''
        _write(self.root, "tests/selfhost/demo/gen_demo_tests.py", empty_gen)
        r = gsb.ensure_bundles(self.root, jobs=1)
        self.assertFalse(r.ok)
        self.assertIn("empty bundle", r.failure_text())


if __name__ == "__main__":
    unittest.main()
