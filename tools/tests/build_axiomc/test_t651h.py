#!/usr/bin/env python3
"""T651h: the repository seed (files, refusal of changed bytes, --verify-seed, --refresh-seed). No WSL, no network:
the build of a commit is replaced by fixed bytes."""

import contextlib
import hashlib
import io
import json
import lzma
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2]
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import bootstrap  # noqa: E402
import build_axiomc  # noqa: E402

DATA = b"\x7fELF" + bytes(range(256)) * 64


class SeedCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.root = self.dir / "repo"
        self.packed = self.root / "bootstrap" / "seed" / "axiomc-x86_64-linux.xz"
        self.info = self.root / "bootstrap" / "seed" / "seed.json"
        self.built = DATA
        self.commits = []
        self.patch(bootstrap, "host_has_stage0", lambda: True)
        self.patch(build_axiomc, "build_seed_from_commit", self.fake_build)
        self.patch(build_axiomc, "_git", lambda root, *args: "c0ffee")

    def patch(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)

    def fake_build(self, root, commit, work):
        self.commits.append(commit)
        return self.built

    def run_main(self, *argv):
        so, se = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = build_axiomc.main(["--root", str(self.root)] + list(argv))
        self.text = so.getvalue() + se.getvalue()
        return rc

    def flip(self, path, offset):
        data = bytearray(path.read_bytes())
        data[offset] ^= 1
        path.write_bytes(bytes(data))

    def test_refresh_writes_both_files_and_verify_accepts_them(self):
        self.assertEqual(self.run_main("--refresh-seed"), 0, self.text)
        info = json.loads(self.info.read_text(encoding="utf-8"))
        self.assertEqual(info["source_commit"], "c0ffee")
        self.assertEqual(info["sha256"], hashlib.sha256(DATA).hexdigest())
        self.assertEqual(info["size"], len(DATA))
        self.assertEqual(info["packed_size"], self.packed.stat().st_size)
        self.assertEqual(lzma.decompress(self.packed.read_bytes()), DATA)
        self.assertEqual(self.run_main("--verify-seed"), 0, self.text)
        self.assertIn("VERIFY-SEED OK", self.text)
        self.assertEqual(self.commits, ["c0ffee", "c0ffee"])

    def test_verify_refuses_another_build_result(self):
        build_axiomc.write_seed_files(str(self.root), DATA, "c0ffee")
        self.built = DATA + b"x"
        self.assertEqual(self.run_main("--verify-seed"), 1)
        self.assertIn("wrong hash, refused", self.text)

    def test_changed_byte_in_the_packed_file_is_refused(self):
        build_axiomc.write_seed_files(str(self.root), DATA, "c0ffee")
        self.flip(self.packed, self.packed.stat().st_size // 2)
        self.assertEqual(self.run_main("--verify-seed"), 1)
        self.assertRegex(self.text, "cannot unpack|wrong hash")
        self.assertEqual(self.commits, [])
        with self.assertRaises(bootstrap.SeedError):
            bootstrap.unpack_repo_seed(str(self.root), str(self.dir / "b"))
        self.assertEqual(list((self.dir / "b" / "seed").iterdir()), [])

    def test_changed_byte_in_the_unpacked_content_is_refused(self):
        build_axiomc.write_seed_files(str(self.root), DATA, "c0ffee")
        changed = bytearray(DATA)
        changed[100] ^= 1
        self.packed.write_bytes(lzma.compress(bytes(changed)))
        with self.assertRaisesRegex(bootstrap.SeedError, "wrong hash, refused"):
            bootstrap.unpack_repo_seed(str(self.root), str(self.dir / "b"))
        self.assertEqual(list((self.dir / "b" / "seed").iterdir()), [])

    def test_changed_unpacked_file_is_replaced_before_it_can_run(self):
        build_axiomc.write_seed_files(str(self.root), DATA, "c0ffee")
        out = Path(bootstrap.unpack_repo_seed(str(self.root), str(self.dir / "b")))
        self.flip(out, 10)
        again = Path(bootstrap.unpack_repo_seed(str(self.root), str(self.dir / "b")))
        self.assertEqual(again.read_bytes(), DATA)

    def test_refresh_refuses_local_paths(self):
        for leak in (b"/home/someone/x", b"C:\\Users\\someone\\x", str(self.root).encode("utf-8")):
            self.built = DATA + leak
            self.assertEqual(self.run_main("--refresh-seed"), 1, self.text)
            self.assertIn("local paths", self.text)
            self.assertFalse(self.packed.exists())

    def test_both_need_a_windows_host(self):
        self.patch(bootstrap, "host_has_stage0", lambda: False)
        for flag in ("--verify-seed", "--refresh-seed"):
            self.assertEqual(self.run_main(flag), 2)
            self.assertIn("only a Windows host", self.text)
        self.assertEqual(self.commits, [])


class CommittedSeed(unittest.TestCase):
    def test_the_repository_seed_matches_seed_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(bootstrap.unpack_repo_seed(str(ROOT), tmp))
            data = out.read_bytes()
        info = json.loads((ROOT / "bootstrap" / "seed" / "seed.json").read_text(encoding="utf-8"))
        self.assertEqual(data[:4], b"\x7fELF")
        self.assertEqual(len(data), info["size"])
        self.assertRegex(info["source_commit"], "^[0-9a-f]{40}$")
        self.assertEqual(build_axiomc.private_paths(data, []), [])


if __name__ == "__main__":
    unittest.main()
