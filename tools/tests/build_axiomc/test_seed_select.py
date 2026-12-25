"""T799n: `resolve_seed_compiler` picks the seed it picked before, and hashes only the binaries it tries.

Every case builds a made-up cache with real manifests, states the entry that must be chosen and the binaries that may
be read, and also compares the choice with `eager_choice` below: the selection as it was before T799n (verify every
entry by hash, then rank the survivors). Python 3 standard library only.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
import bootstrap  # noqa: E402

STACK = 64 << 20
BUNDLE = "b" * 64
CURRENT = {"compiler/a.ax": "1" * 64}
HEAD = {"compiler/a.ax": "2" * 64}


def eager_choice(cache, head_files, low_memory=False):
    """Name of the seed the pre-T799n code chose (None on a miss): every entry is hashed before any is ranked."""
    if not os.path.isdir(cache):
        return None
    for opt in ("O1", "O0"):
        flags = {"opt": opt, "stack_reserve": STACK}
        if low_memory:
            flags["low_memory"] = True
        exp = bootstrap.seed_cache_inputs(CURRENT, BUNDLE, flags)
        name = bootstrap.exe_name("axiomc2_%s%s_%s" % (opt, "_lowmem" if low_memory else "", exp["inputs_hash"][:16]))
        if bootstrap.reuse_blocker(os.path.join(cache, name), exp) is None:
            return name
    valid = []
    for name in sorted(os.listdir(cache)):
        cand = os.path.join(cache, name)
        if not bootstrap._is_cached_compiler_name(name) or not os.path.isfile(bootstrap.manifest_path(cand)):
            continue
        try:
            with open(bootstrap.manifest_path(cand), "r", encoding="utf-8") as f:
                m = json.load(f)
        except ValueError:
            continue
        if not isinstance(m, dict) or m.get("schema") != bootstrap.MANIFEST_SCHEMA or m.get("kind") != "stage2":
            continue
        if (m.get("flags") or {}).get("stack_reserve") != STACK:
            continue
        exp = bootstrap.make_inputs(m["kind"], m.get("files") or {}, m.get("producer_sha256", ""),
                                    m.get("bundle_sha256", ""), m.get("flags") or {})
        if bootstrap.reuse_blocker(cand, exp) is not None:
            continue
        if not low_memory and (m.get("flags") or {}).get("low_memory"):
            continue
        valid.append((cand, m, os.path.getmtime(cand)))
    if head_files is not None:
        digest = bootstrap.files_digest(head_files)
        matches = [e for e in valid if e[1].get("sources_sha256") == digest]
        valid = matches or valid
    valid.sort(key=lambda e: ((e[1].get("flags") or {}).get("opt") == "O1", e[2], e[0]), reverse=True)
    return os.path.basename(valid[0][0]) if valid else None


class SeedSelect(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="t799n-seed-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), ignore_errors=True)
        self.cache = self.tmp / "compiler-cache"
        self.cache.mkdir()
        self.hashed = []
        self.serial = 0

    def entry(self, mtime, opt="O1", files=None, low_memory=False, stack=STACK):
        """A sound cache entry; `files` None gives it sources of its own. Returns its file name."""
        self.serial += 1
        files = {"compiler/a.ax": "%064x" % (1000 + self.serial)} if files is None else files
        flags = {"opt": opt, "stack_reserve": stack}
        if low_memory:
            flags["low_memory"] = True
        exp = bootstrap.seed_cache_inputs(files, BUNDLE, flags)
        name = bootstrap.exe_name("axiomc2_%s%s_%s" % (opt, "_lowmem" if low_memory else "", exp["inputs_hash"][:16]))
        path = self.cache / name
        path.write_bytes(("compiler %d" % self.serial).encode("ascii"))
        bootstrap.write_manifest(str(path), exp)
        os.utime(str(path), (1_000_000_000 + mtime, 1_000_000_000 + mtime))
        return name

    def damage(self, name):
        """Other bytes of the same size and time: only the hash can tell."""
        path = self.cache / name
        st = path.stat()
        path.write_bytes(b"X" * st.st_size)
        os.utime(str(path), (st.st_atime, st.st_mtime))

    def edit_manifest(self, name, **fields):
        mp = Path(bootstrap.manifest_path(str(self.cache / name)))
        rec = json.loads(mp.read_text(encoding="utf-8"))
        rec.update(fields)
        mp.write_text(json.dumps(rec), encoding="utf-8")

    def choose(self, head=None, low_memory=False, cache=None):
        """`(chosen name or None, reason)`; asserts that the pre-T799n selection agrees and records what was read."""
        cache = str(cache or self.cache)
        expected = eager_choice(cache, head, low_memory)
        real = bootstrap.sha256_file
        del self.hashed[:]

        def counted(path):
            self.hashed.append(os.path.basename(path))
            return real(path)

        with mock.patch.object(bootstrap, "sha256_file", counted), \
                mock.patch.object(bootstrap, "collect_head_source_hashes", lambda root, files: head):
            seed, reason = bootstrap.resolve_seed_compiler(
                "auto", cache, str(self.tmp), CURRENT, BUNDLE, STACK, low_memory=low_memory)
        name = None if seed is None else os.path.basename(seed)
        self.assertEqual(name, expected, reason)
        return name, reason

    def check(self, want, read, **kw):
        name, reason = self.choose(**kw)
        self.assertEqual(name, want, reason)
        self.assertEqual(self.hashed, read, reason)
        return reason

    # -- order ----------------------------------------------------------------------------------------------------
    def test_exact_hit_beats_newer_entries_and_reads_one_binary(self):
        exact = self.entry(1, files=CURRENT)
        self.entry(50)
        self.assertIn("exact inputs", self.check(exact, [exact]))

    def test_exact_hit_o0_when_there_is_no_exact_o1(self):
        exact = self.entry(1, opt="O0", files=CURRENT)
        self.entry(50)
        self.check(exact, [exact])

    def test_head_match_beats_newer_entries(self):
        head = self.entry(1, files=HEAD)
        self.entry(50)
        self.assertIn("HEAD base commit", self.check(head, [head], head=HEAD))

    def test_head_match_prefers_o1_over_a_newer_o0(self):
        o1 = self.entry(1, files=HEAD)
        self.entry(50, opt="O0", files=HEAD)
        self.check(o1, [o1], head=HEAD)

    def test_newest_entry_reads_one_binary(self):
        self.entry(1)
        newest = self.entry(30)
        self.entry(20)
        self.assertIn("cached stage2", self.check(newest, [newest]))

    def test_o1_is_preferred_over_a_newer_o0(self):
        o1 = self.entry(1)
        self.entry(50, opt="O0")
        self.check(o1, [o1])

    def test_equal_mtime_is_decided_by_the_path(self):
        names = [self.entry(5), self.entry(5), self.entry(5)]
        self.check(max(names), [max(names)])

    # -- low memory -------------------------------------------------------------------------------------------------
    def test_low_memory_entry_is_not_used_by_a_normal_build(self):
        normal = self.entry(1)
        self.entry(50, low_memory=True)
        self.check(normal, [normal])

    def test_low_memory_build_takes_its_exact_entry(self):
        exact = self.entry(1, files=CURRENT, low_memory=True)
        self.entry(50)
        self.check(exact, [exact], low_memory=True)

    def test_low_memory_build_may_fall_back_to_any_entry(self):
        self.entry(1, low_memory=True)
        newest = self.entry(50)
        self.check(newest, [newest], low_memory=True)

    # -- entries that are ruled out without reading them ------------------------------------------------------------
    def test_broken_manifests_are_skipped_without_reading_the_binary(self):
        good = self.entry(1)
        garbage, missing, schema, kind, stale, stack = [self.entry(90 + i) for i in range(6)]
        Path(bootstrap.manifest_path(str(self.cache / garbage))).write_bytes(b"{not json")
        os.remove(bootstrap.manifest_path(str(self.cache / missing)))
        self.edit_manifest(schema, schema=99)
        self.edit_manifest(kind, kind="stage3")
        self.edit_manifest(stale, files={"compiler/a.ax": "f" * 64})  # no longer what inputs_hash was made of
        self.edit_manifest(stack, flags={"opt": "O1", "stack_reserve": 1})
        self.check(good, [good])

    def test_wrong_size_and_empty_binaries_are_skipped_without_reading_them(self):
        good = self.entry(1)
        longer, empty = self.entry(90), self.entry(91)
        with open(str(self.cache / longer), "ab") as f:
            f.write(b"!")
        (self.cache / empty).write_bytes(b"")
        self.edit_manifest(empty, output_size=0)
        self.check(good, [good])

    def test_foreign_host_names_are_ignored(self):
        good = self.entry(1)
        newer = self.entry(90)
        foreign = "axiomc2_O1_%s" % ("0" * 16) if bootstrap.hostenv.EXE_SUFFIX else newer + ".exe"
        for suffix in ("", bootstrap.MANIFEST_SUFFIX):
            os.replace(str(self.cache / (newer + suffix)), str(self.cache / (foreign + suffix)))
        self.check(good, [good])

    # -- wrong hash ----------------------------------------------------------------------------------------------
    def test_damaged_best_entry_is_refused_and_the_next_one_used(self):
        self.entry(1)
        second = self.entry(20)
        best = self.entry(30)
        self.damage(best)
        self.check(second, [best, second])

    def test_damaged_head_match_falls_back_to_the_next_head_match(self):
        other = self.entry(1, opt="O0", files=HEAD)
        best = self.entry(2, files=HEAD)
        self.entry(50)
        self.damage(best)
        self.check(other, [best, other], head=HEAD)

    def test_damaged_only_head_match_falls_back_to_the_newest_entry(self):
        head = self.entry(2, files=HEAD)
        newest = self.entry(50)
        self.damage(head)
        self.check(newest, [head, newest], head=HEAD)

    def test_damaged_exact_entry_is_read_once(self):
        other = self.entry(1)
        exact = self.entry(50, files=CURRENT)
        self.damage(exact)
        self.check(other, [exact, other])

    def test_nothing_but_damaged_entries_is_a_miss(self):
        a, b = self.entry(1), self.entry(2)
        self.damage(a)
        self.damage(b)
        self.assertIn("no valid cached stage2 compiler", self.check(None, [b, a]))

    def test_empty_and_missing_cache(self):
        self.assertIn("no valid cached stage2 compiler", self.check(None, []))
        self.assertIn("not found", self.check(None, [], cache=self.tmp / "nowhere"))


if __name__ == "__main__":
    unittest.main()
