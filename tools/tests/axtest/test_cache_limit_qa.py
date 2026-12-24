"""QA tests for the size maintenance (T799c): deletions under a lookup never make a wrong hit, and the
maintenance lock does not outlive its owner. Python 3 standard library only."""

import hashlib
import subprocess
import sys
import threading
import unittest

from test_cache_limit import MAX, TOOLS, Tree, axtest_cache


class QaLimitTests(Tree):
    def test_lookups_during_maintenance_never_give_a_wrong_hit(self):
        root = self.cache / "root"
        root.mkdir()
        (root / "dep.txt").write_text("v1", encoding="utf-8")
        limit = 1 << 16                                  # small: most entries are removed again and again
        cache = axtest_cache.Cache(self.cache / "c", root, root / "dep.txt", [], max_bytes=limit)
        keys = [hashlib.sha256(b"t%d" % i).hexdigest() for i in range(150)]
        results = {"interp": {"state": "PASS"}}
        deps = cache.with_digests([["file", "dep.txt"]])
        stop, errors, removed = threading.Event(), [], [0]

        def prune():
            try:
                while not stop.is_set():
                    removed[0] += axtest_cache.maintain(cache.dir, limit, 50, 0.2)
            except Exception as e:  # noqa: BLE001
                errors.append(repr(e))

        t = threading.Thread(target=prune)
        t.start()
        try:
            for _round in range(3):
                for i, pk in enumerate(keys):
                    cache.store("t%d" % i, pk, {"id": i}, deps, deps, results, "superset")
                    j = (i * 7) % len(keys)
                    rec = cache.lookup(keys[j], {"id": j})
                    if rec is not None:
                        self.assertEqual((rec["test"], rec["results"]), ("t%d" % j, results))
        finally:
            stop.set()
            t.join(60)
        self.assertEqual((errors, cache.deleted_corrupt), ([], 0))
        axtest_cache.maintain(cache.dir, limit, 1000, 30.0)
        (root / "dep.txt").write_text("v2 changed", encoding="utf-8")
        cache._tree_memo.clear()
        self.assertEqual([i for i, pk in enumerate(keys) if cache.lookup(pk, {"id": i})], [])

    def test_lock_of_a_killed_process_is_free(self):
        self.add(80, prefix="00")
        lock = str(self.cache / "gc.lock")
        code = ("import sys, time; sys.path.insert(0, %r); import axtest_cache as c; "
                "l = c._Lock(%r); print(l.ok, flush=True); time.sleep(60)" % (str(TOOLS), lock))
        owner = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
        try:
            self.assertEqual(owner.stdout.readline().strip(), b"True")
            self.assertEqual(axtest_cache.maintain(self.cache, MAX, 1000, 30.0), 0)
        finally:
            owner.kill()
            owner.wait(60)
            owner.stdout.close()
        self.assertGreater(axtest_cache.maintain(self.cache, MAX, 1000, 30.0), 0)


if __name__ == "__main__":
    unittest.main()
