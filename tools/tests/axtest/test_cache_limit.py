"""Size limit of the axtest result cache (T799c): maintenance by units instead of a walk of every entry.

Entries are laid out as the runner lays them out (`entries/<pk[:2]>/<prekey>/<fullkey>.json`); the last class runs
the real runner with the stub compiler. Python 3 standard library only.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent.parent

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(TOOLS))
import axtest_cache  # noqa: E402
from test_cache import CacheCase, PASS_RUN  # noqa: E402

SIZE = 1000
MAX = 1 << 24          # 256 units of 64 KiB


class Tree(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp(prefix="axtest-gc-"))
        self.n = 0

    def tearDown(self):
        shutil.rmtree(self.cache, ignore_errors=True)

    def add(self, count, prefix="", age=0, size=SIZE):
        """`count` entries, `age` seconds old; `prefix` puts them into one unit."""
        out = []
        for _ in range(count):
            self.n += 1
            pk = prefix + hashlib.sha256(b"%d" % self.n).hexdigest()[len(prefix):]
            d = self.cache / "entries" / pk[:2] / pk
            d.mkdir(parents=True, exist_ok=True)
            p = d / (pk + ".json")
            p.write_bytes(b"x" * size)
            t = time.time() - age
            os.utime(str(p), (t, t))
            out.append(p)
        return out

    def state(self):
        return json.loads((self.cache / "gc.json").read_text(encoding="utf-8"))


class LimitTests(Tree):
    def test_units_follow_the_limit(self):
        self.assertEqual(axtest_cache.unit_depth(axtest_cache.DEFAULT_MAX_BYTES), 3)
        self.assertEqual(axtest_cache.unit_depth(MAX), 2)
        self.assertEqual(axtest_cache.unit_depth(1 << 20), 0)

    def test_limit_held_over_many_runs(self):
        limit = 1 << 18                                       # one unit: the whole tree
        for _run in range(30):
            self.add(40)
            axtest_cache.maintain(self.cache, limit, 40, 30.0)
            self.assertLessEqual(axtest_cache.cache_size(self.cache)[1], limit)
        self.assertGreater(axtest_cache.cache_size(self.cache)[0], 0)

    def test_limit_held_over_many_runs_with_units(self):
        # every new entry falls into one of the 16 units under `a`: they fill up and are cut while runs go on
        share = MAX // 256
        for run in range(60):
            self.add(20, prefix="a%x" % (run % 16))
            for _ in range(4):
                axtest_cache.maintain(self.cache, MAX, 20, 30.0)
        for u in range(16):
            size = sum(p.stat().st_size for p in (self.cache / "entries" / ("a%x" % u)).rglob("*.json"))
            self.assertLessEqual(size, share, "unit a%x" % u)

    def test_longest_unused_goes_first(self):
        old = self.add(40, prefix="00", age=5000)
        new = self.add(40, prefix="00", age=10)
        (self.cache / "gc.json").write_text('{"units": 256, "next": 0}', encoding="utf-8")
        axtest_cache.maintain(self.cache, MAX, 1, 30.0)
        self.assertTrue(all(p.exists() for p in new))
        left = sum(p.exists() for p in old)
        self.assertEqual(left, int(MAX // 256 * axtest_cache.UNIT_KEEP) // SIZE - 40)

    def test_work_per_run_is_bounded(self):
        for u in range(256):
            self.add(2, prefix="%02x" % u)
        (self.cache / "gc.json").write_text('{"units": 256, "next": 0}', encoding="utf-8")
        axtest_cache.maintain(self.cache, MAX, 2, 30.0)         # 2 stored: 16 entries looked at, 8 units
        self.assertEqual(self.state(), {"units": 256, "next": 8, "owed": 0})
        axtest_cache.maintain(self.cache, MAX, 100, 0.0)        # no time: one unit, the rest stays owed
        self.assertEqual(self.state(), {"units": 256, "next": 9, "owed": 798})
        axtest_cache.maintain(self.cache, MAX, 1000, 30.0)      # never more than one round
        self.assertEqual(self.state(), {"units": 256, "next": 9, "owed": 0})

    def test_damaged_or_foreign_state(self):
        for text in (b"", b"{", b"[1]", b'{"units": 256, "next": "x"}', b'{"units": 256, "next": 9999}',
                     b'{"units": 4096, "next": 4000, "owed": "y"}', b"\xff\xfe"):
            self.add(80, prefix="7f", age=100)
            (self.cache / "gc.json").write_bytes(text)
            axtest_cache.maintain(self.cache, MAX, 1000, 30.0)
            self.assertLessEqual(axtest_cache.cache_size(self.cache)[1], MAX // 256, text)
            self.assertEqual(self.state()["units"], 256)

    def test_second_run_leaves_the_work_to_the_first(self):
        self.add(80, prefix="00")
        lock = axtest_cache._Lock(str(self.cache / "gc.lock"))
        self.assertTrue(lock.ok)
        try:
            self.assertEqual(axtest_cache.maintain(self.cache, MAX, 1000, 30.0), 0)
            self.assertIsNone(axtest_cache.prune_all(self.cache, MAX))
            self.assertEqual(axtest_cache.cache_size(self.cache)[0], 80)
        finally:
            lock.close()
        self.assertGreater(axtest_cache.maintain(self.cache, MAX, 1000, 30.0), 0)

    def test_two_processes_at_once(self):
        for u in range(16):
            self.add(100, prefix="a%x" % u)
        code = ("import sys; sys.path.insert(0, %r); import axtest_cache as c; "
                "[c.maintain(%r, %d, 1000, 30.0) for _ in range(3)]" % (str(TOOLS), str(self.cache), MAX))
        procs = [subprocess.Popen([sys.executable, "-c", code]) for _ in range(3)]
        self.assertEqual([p.wait(120) for p in procs], [0, 0, 0])
        for u in range(16):
            size = sum(p.stat().st_size for p in (self.cache / "entries" / ("a%x" % u)).rglob("*.json"))
            self.assertLessEqual(size, MAX // 256)

    def test_killed_during_prune(self):
        for u in range(32):
            self.add(100, prefix="%02x" % u)
        (self.cache / "gc.json").write_text('{"units": 256, "next": 0}', encoding="utf-8")
        # the process stops itself after 1000 deletions, without any cleanup
        code = ("import os, sys, time; sys.path.insert(0, %r); import axtest_cache as c\n"
                "real, n = c._delete_owned, [0]\n"
                "def rm(d, p):\n"
                "    n[0] += 1\n"
                "    time.sleep(0.001)\n"
                "    if n[0] > 1000: os._exit(9)\n"
                "    return real(d, p)\n"
                "c._delete_owned = rm\n"
                "c.maintain(%r, %d, 100000, 60.0)\n" % (str(TOOLS), str(self.cache), MAX))
        self.assertEqual(subprocess.run([sys.executable, "-c", code], timeout=120).returncode, 9)
        self.assertGreater(self.state()["next"], 0)            # the position survived
        axtest_cache.maintain(self.cache, MAX, 100000, 60.0)   # the lock did not
        for u in range(32):
            size = sum(p.stat().st_size for p in (self.cache / "entries" / ("%02x" % u)).rglob("*.json"))
            self.assertLessEqual(size, MAX // 256)

    def test_old_leftovers_are_removed(self):
        [p] = self.add(1, prefix="00")
        stale_dir = self.cache / "entries" / "00" / ("00" + "1" * 62)
        young_dir = self.cache / "entries" / "00" / ("00" + "2" * 62)
        stale_dir.mkdir(parents=True)
        young_dir.mkdir(parents=True)
        tmp = p.parent / (".tmp-1-" + "d" * 32)
        tmp.write_bytes(b"half")
        t = time.time() - 7200
        os.utime(str(stale_dir), (t, t))
        os.utime(str(tmp), (t, t))
        (self.cache / "gc.json").write_text('{"units": 256, "next": 0}', encoding="utf-8")
        axtest_cache.maintain(self.cache, MAX, 1, 30.0)
        self.assertEqual((stale_dir.exists(), young_dir.exists(), tmp.exists(), p.exists()),
                         (False, True, False, True))

    def test_nothing_stored_touches_nothing(self):
        cache = axtest_cache.Cache(self.cache, self.cache, __file__, [], max_bytes=MAX)
        self.add(80, prefix="00")
        with mock.patch.object(axtest_cache, "maintain", side_effect=AssertionError):
            self.assertEqual(cache.maintain(), 0)

    def test_commands(self):
        self.add(80, prefix="00", age=100)

        def run(*args):
            return subprocess.run([sys.executable, str(TOOLS / "axtest_cache.py"), *args, "--cache-dir",
                                   str(self.cache), "--cache-max-mb", "16"], stdout=subprocess.PIPE,
                                  timeout=120).stdout.decode("utf-8")

        self.assertIn("80 entries, 0.1 MiB", run("size"))
        self.assertIn("removed 28 entries", run("prune"))
        self.assertIn(" 52 entries", run("size"))
        self.assertIn(" 0 entries", run("clear"))
        self.assertFalse((self.cache / "entries").exists())


def link_dir(link, target):
    """A directory junction (Windows) or symbolic link."""
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, stdout=subprocess.DEVNULL)
    else:
        os.symlink(str(target), str(link), target_is_directory=True)


def tree_of(d):
    return sorted(p.relative_to(d).as_posix() for p in Path(d).rglob("*"))


class SafetyTests(Tree):
    """`--cache-dir` can name any directory: only the cache's own files may ever be deleted."""

    FOREIGN = ("entries/notes.txt", "entries/chapter1.txt", "entries/photos/2024/holiday.jpg",
               "entries/ab/notes.txt", "deps-index/a.txt", "deps-index/ab/report.json")

    def put(self, rel, size=2 << 20, base=None):
        p = (base or self.cache) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"u" * size)
        t = time.time() - 9000
        os.utime(str(p), (t, t))
        return p

    def run_tool(self, *args, script=TOOLS / "axtest_cache.py"):
        r = subprocess.run([sys.executable, str(script), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=120)
        return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    def test_a_folder_that_is_no_cache_is_refused(self):
        for rel in self.FOREIGN:
            self.put(rel)
        before = tree_of(self.cache)
        for action in ("clear", "prune"):
            rc, out = self.run_tool(action, "--cache-dir", str(self.cache), "--cache-max-mb", "1")
            self.assertEqual(rc, 2, out)
            self.assertIn("does not look like", out)
            self.assertEqual(tree_of(self.cache), before)
        self.assertEqual(self.run_tool("clear", "--cache-dir", str(self.cache / "missing"))[0], 2)

    def test_foreign_files_in_a_cache_stay(self):
        [mine] = self.add(1)
        foreign = [self.put(rel) for rel in self.FOREIGN]
        inside = self.put("notes.txt", base=mine.parent)
        foreign += [inside, self.put(".tmp-mine", base=mine.parent), self.put(mine.name + ".bak", base=mine.parent)]
        axtest_cache.maintain(self.cache, 1 << 16, 1000, 30.0)
        rc, out = self.run_tool("prune", "--cache-dir", str(self.cache), "--cache-max-mb", "0")
        self.assertEqual(rc, 0, out)
        self.assertFalse(mine.exists())
        self.assertTrue(all(p.exists() for p in foreign))
        [mine] = self.add(1)
        rc, out = self.run_tool("clear", "--cache-dir", str(self.cache))
        self.assertEqual(rc, 0, out)
        self.assertFalse(mine.exists())
        self.assertTrue(all(p.exists() for p in foreign), out)
        self.assertEqual(sum("left alone" in ln for ln in out.splitlines()), 1, out)
        self.assertIn("(and 4 more)", out)

    def test_links_and_junctions_are_not_followed(self):
        outside = Path(tempfile.mkdtemp(prefix="axtest-outside-"))
        self.addCleanup(shutil.rmtree, outside, True)
        key, shard_key = "ab" + "1" * 62, "cd" + "2" * 62
        self.put("%s/%s.json" % (key, key), base=outside)
        self.put("shard/%s/%s.json" % (shard_key, shard_key), base=outside)
        before = tree_of(outside)
        [mine] = self.add(1, prefix="ab")
        link_dir(self.cache / "entries" / "ab" / key, outside / key)        # a key folder
        link_dir(self.cache / "entries" / "cd", outside / "shard")          # a shard
        for args in (("prune", "--cache-max-mb", "0"), ("clear",)):
            rc, out = self.run_tool(*args, "--cache-dir", str(self.cache))
            self.assertEqual(rc, 0, out)
            self.assertEqual(tree_of(outside), before, out)
        self.assertFalse(mine.exists())
        link_dir(self.cache / "deps-index", outside)                        # a top folder
        (self.cache / "probe.json").write_text('{"x": "exact"}', encoding="utf-8")
        self.assertEqual(self.run_tool("clear", "--cache-dir", str(self.cache))[0], 0)
        self.assertEqual(tree_of(outside), before)

    def test_empty_cache_dir_is_an_error_not_the_default(self):
        # run a copy of the tool, so that the "default cache" it could fall back to is a scratch one
        tools = self.cache / "tools"
        tools.mkdir()
        shutil.copy(str(TOOLS / "axtest_cache.py"), str(tools))
        key = "ab" + "3" * 62
        mine = self.put("_workspaces/artifacts/axtest-cache/entries/ab/%s/%s.json" % (key, key), size=10)
        for value in ("", "   "):
            for action in ("clear", "prune", "size"):
                rc, out = self.run_tool(action, "--cache-dir", value, script=tools / "axtest_cache.py")
                self.assertEqual(rc, 2, out)
                self.assertIn("empty", out)
            rc, out = self.run_tool("--root", str(self.cache), "--cache-dir", value, "--list",
                                    script=TOOLS / "axtest.py")
            self.assertEqual(rc, 2, out)
            self.assertIn("empty", out)
        self.assertTrue(mine.exists())

    def test_unreadable_state_is_replaced(self):
        for text in (b"[" * 100000, b'{"a":' * 100000):
            self.add(80, prefix="00", age=100)
            (self.cache / "gc.json").write_bytes(text)
            axtest_cache.maintain(self.cache, MAX, 1000, 30.0)
            self.assertLessEqual(axtest_cache.cache_size(self.cache)[1], MAX // 256)
            self.assertEqual(self.state()["units"], 256)

    def test_clear_reports_a_failed_deletion(self):
        [mine] = self.add(1)
        with mock.patch.object(axtest_cache.os, "remove", side_effect=PermissionError):
            with mock.patch.object(sys, "stderr"), mock.patch("builtins.print"):
                self.assertEqual(axtest_cache.command(["clear", "--cache-dir", str(self.cache)]), 1)
        self.assertTrue(mine.exists())

    def test_entry_removed_during_a_lookup_is_a_plain_miss(self):
        [mine] = self.add(1)
        cache = axtest_cache.Cache(self.cache, self.cache, __file__, [], max_bytes=MAX)
        real = axtest_cache.read_json

        def gone(path):
            if Path(path) == mine:
                mine.unlink()
            return real(path)

        with mock.patch.object(axtest_cache, "read_json", gone):
            self.assertIsNone(cache.lookup(mine.parent.name, {}))
        self.assertEqual(cache.deleted_corrupt, 0)

    def test_a_new_large_entry_is_not_the_first_to_go(self):
        old = self.add(40, prefix="00", age=500)
        for size in (MAX // 256 - 100, MAX // 128):
            [big] = self.add(1, prefix="00", size=size)
            (self.cache / "gc.json").write_text('{"units": 256, "next": 0}', encoding="utf-8")
            axtest_cache.maintain(self.cache, MAX, 1, 30.0)
            self.assertTrue(big.exists(), size)
        self.assertFalse(any(p.exists() for p in old))


class RunnerTests(CacheCase):
    def test_runner_holds_the_limit_and_takes_over_a_cache(self):
        self.put("run/a.ax", PASS_RUN)
        self.ax()
        [mine] = self.entries()
        # an existing cache directory of an earlier runner: entries only, more than the limit, no gc.json
        for i in range(400):
            pk = hashlib.sha256(b"%d" % i).hexdigest()
            p = self.cache / "entries" / pk[:2] / pk / (pk + ".json")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x" * 4000)
            os.utime(str(p), (time.time() - 1000, time.time() - 1000))
        self.assert_all(self.ax("--cache-max-mb", "1"), "PASS", True)      # a hit stores, and prunes, nothing
        self.assertEqual(len(self.entries()), 401)
        self.put("run/b.ax", PASS_RUN)
        self.ax("--cache-max-mb", "1")
        self.assertLessEqual(axtest_cache.cache_size(self.cache)[1], 1 << 20)
        self.assertTrue(mine.exists())                                     # used lately: kept
        self.assert_all(self.ax(), "PASS", True)


if __name__ == "__main__":
    unittest.main()
