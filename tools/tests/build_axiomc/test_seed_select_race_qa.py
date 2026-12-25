"""T799n (QA gate): the seed lookup when the compiler cache changes while it runs, or between two lookups.

A binary that was ranked but not yet verified may be deleted, damaged or replaced by another task that shares the cache.
It must never be returned on the strength of what was read earlier. Python 3 standard library only.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_seed_select as base  # noqa: E402

bootstrap = base.bootstrap


class SeedRace(unittest.TestCase):
    setUp = base.SeedSelect.setUp
    entry = base.SeedSelect.entry
    damage = base.SeedSelect.damage

    def lookup(self, after_ranking=None):
        """Name of the chosen seed; `after_ranking(name)` runs once an entry was ranked and before it is verified."""
        real = bootstrap._cached_stage2_candidate

        def ranked(cand, **kw):
            known = real(cand, **kw)
            if after_ranking is not None:
                after_ranking(os.path.basename(cand))
            return known

        with mock.patch.object(bootstrap, "_cached_stage2_candidate", ranked), \
                mock.patch.object(bootstrap, "collect_head_source_hashes", lambda root, files: None):
            seed, _reason = bootstrap.resolve_seed_compiler(
                "auto", str(self.cache), str(self.tmp), base.CURRENT, base.BUNDLE, base.STACK)
        return None if seed is None else os.path.basename(seed)

    def check_best_changes(self, change):
        good, best = self.entry(1), self.entry(9)
        self.assertEqual(self.lookup(lambda name: change(best) if name == best else None), good)

    def test_best_entry_deleted_before_it_is_verified(self):
        self.check_best_changes(lambda best: os.remove(str(self.cache / best)))

    def test_best_entry_damaged_before_it_is_verified(self):
        self.check_best_changes(self.damage)

    def test_best_entry_replaced_by_another_sound_build(self):
        def replace(best):
            other = bootstrap.seed_cache_inputs({"compiler/a.ax": "3" * 64}, base.BUNDLE,
                                                {"opt": "O1", "stack_reserve": base.STACK})
            (self.cache / best).write_bytes(b"another compiler")
            bootstrap.write_manifest(str(self.cache / best), other)
        self.check_best_changes(replace)

    def test_a_refusal_or_an_acceptance_is_not_remembered_by_the_next_lookup(self):
        good, best = self.entry(1), self.entry(9)
        path = self.cache / best
        sound, st = path.read_bytes(), path.stat()
        self.damage(best)
        self.assertEqual(self.lookup(), good)
        path.write_bytes(sound)
        os.utime(str(path), (st.st_atime, st.st_mtime))
        self.assertEqual(self.lookup(), best)
        self.damage(best)
        self.assertEqual(self.lookup(), good)


if __name__ == "__main__":
    unittest.main()
