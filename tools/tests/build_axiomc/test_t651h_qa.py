#!/usr/bin/env python3
"""T651h QA: --refresh-seed / --verify-seed end to end over a real git repository and a real temporary worktree (only
the compiler build is a stub committed in that repository), and the refusals test_t651h.py does not cover."""

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import bootstrap  # noqa: E402
import build_axiomc  # noqa: E402

# Stands for tools/build_axiomc.py of a commit: "builds" <out>/linux/axiomc from the committed file `source`.
STUB = """import os, sys
out = sys.argv[sys.argv.index("--out") + 1]
src = open(os.path.join(os.path.dirname(__file__), "..", "source"), "rb").read()
if src == b"broken":
    sys.exit(7)
assert "--full-chain" in sys.argv and sys.argv[-1] == "x86_64-linux"
os.makedirs(os.path.join(out, "linux"))
open(os.path.join(out, "linux", "axiomc"), "wb").write(b"\\x7fELF" + src)
"""


class RealWorktree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        (self.root / "tools").mkdir(parents=True)
        (self.root / "tools" / "build_axiomc.py").write_text(STUB, encoding="utf-8")
        self.packed = self.root / "bootstrap" / "seed" / "axiomc-x86_64-linux.xz"
        self.info = self.root / "bootstrap" / "seed" / "seed.json"
        self.git("init", "-q")
        self.first = self.commit(b"one")
        p = mock.patch.object(bootstrap, "host_has_stage0", lambda: True)
        p.start()
        self.addCleanup(p.stop)

    def git(self, *args):
        r = subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "-c", "commit.gpgsign=false"] + list(args),
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.stdout.decode().strip()

    def commit(self, source):
        (self.root / "source").write_bytes(source)
        self.git("add", "source", "tools")
        self.git("commit", "-q", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def run_main(self, *argv):
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = build_axiomc.main(["--root", str(self.root)] + list(argv))
        self.text = so.getvalue() + se.getvalue()
        self.assertEqual(len(self.git("worktree", "list").splitlines()), 1, "temporary worktree left behind")
        return rc

    def test_refresh_then_verify_use_the_committed_source(self):
        (self.root / "source").write_bytes(b"uncommitted")
        self.assertEqual(self.run_main("--refresh-seed"), 0, self.text)
        info = json.loads(self.info.read_text(encoding="utf-8"))
        self.assertEqual(info["source_commit"], self.first)
        self.assertEqual(info["sha256"], hashlib.sha256(b"\x7fELFone").hexdigest())
        self.assertEqual(self.run_main("--verify-seed"), 0, self.text)

        second = self.commit(b"two")
        self.assertEqual(self.run_main("--verify-seed"), 0, "the recorded commit counts, not HEAD: " + self.text)
        info["source_commit"] = second
        self.info.write_text(json.dumps(info), encoding="utf-8")
        self.assertEqual(self.run_main("--verify-seed"), 1)
        self.assertIn("wrong hash, refused", self.text)
        self.assertEqual(self.run_main("--refresh-seed", self.first), 0, self.text)
        self.assertEqual(json.loads(self.info.read_text(encoding="utf-8"))["source_commit"], self.first)

    def test_failed_refresh_writes_nothing(self):
        self.commit(b"broken")
        self.assertEqual(self.run_main("--refresh-seed"), 1)
        self.assertIn("exit code 7", self.text)
        self.assertEqual(self.run_main("--refresh-seed", "no-such-commit"), 1)
        self.git("checkout", "-q", "-b", "side", self.first)
        other = self.commit(b"side")
        self.git("checkout", "-q", "-")
        self.assertEqual(self.run_main("--refresh-seed", other), 1, "a commit of another branch is accepted")
        self.assertFalse(self.packed.exists())
        self.assertFalse(self.info.exists())


class Refusals(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        build_axiomc.write_seed_files(str(self.dir), b"\x7fELF" + bytes(range(256)) * 64, "c0ffee")
        self.packed = self.dir / "bootstrap" / "seed" / "axiomc-x86_64-linux.xz"
        self.info = self.dir / "bootstrap" / "seed" / "seed.json"
        self.seed = self.dir / "b" / "seed"
        # What an unpack killed half-way would leave.
        self.seed.mkdir(parents=True)
        self.partial = self.seed / (bootstrap.exe_name("axiomc-seed") + ".unverified")
        self.partial.write_bytes(b"half")

    def refused(self, pattern):
        with self.assertRaisesRegex(bootstrap.SeedError, pattern):
            bootstrap.unpack_repo_seed(str(self.dir), str(self.dir / "b"))
        self.assertFalse((self.seed / bootstrap.exe_name("axiomc-seed")).exists())

    def test_truncated_and_empty(self):
        data = self.packed.read_bytes()
        for n in (len(data) // 2, len(data) - 1, 0):
            self.packed.write_bytes(data[:n])
            self.refused("cannot unpack|wrong hash")
            self.assertFalse(self.partial.exists())

    def test_seed_json_missing_or_broken(self):
        for text in ("{", "{}", '{"sha256": null}', "[]", None):
            if text is None:
                self.info.unlink()
            else:
                self.info.write_text(text, encoding="utf-8")
            self.refused('cannot read the "sha256"')

    def test_partial_file_of_a_killed_unpack_is_replaced(self):
        out = Path(bootstrap.unpack_repo_seed(str(self.dir), str(self.dir / "b")))
        self.assertEqual(out.read_bytes()[:4], b"\x7fELF")
        self.assertEqual([p.name for p in self.seed.iterdir()], [out.name])


if __name__ == "__main__":
    unittest.main()
