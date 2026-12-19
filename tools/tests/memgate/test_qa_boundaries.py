"""QA boundary tests for tools/memgate.py (T781 gate, round 0): exact tolerance edges, the ratchet under failures and
`--only`, heap_peak regression, malformed `--allow-raise`, no-churn of an unchanged baseline. Python 3 stdlib only."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_memgate as tm  # noqa: E402

GOOD = {"b1_hello_O1": {"arenas": 1000000, "rss": 100.0}, "b3_x": {"arenas": 2000000, "rss": 400.0, "heap": 500000}}


def cfg(**edits):
    c = json.loads(json.dumps(GOOD))
    for path, v in edits.items():
        wid, key = path.split("__")
        c[wid][key] = v
    return c


class Edges(tm.Fixture):
    def test_exactly_two_percent_passes_one_byte_more_fails(self):
        self.stub_cfg_write(**cfg(b1_hello_O1__arenas=1020000))
        rc, out, err = self.go("--corpus", "small")
        self.assertEqual(rc, 0, out + err)
        self.stub_cfg_write(**cfg(b1_hello_O1__arenas=1020001))
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("MEMGATE FAIL b1_hello_O1: arenas_bytes 1020001", out)

    def test_rss_exactly_fifteen_percent_passes(self):
        # stub adds +3.0 MB to every second run; the compared RSS is the minimum of the two runs
        self.stub_cfg_write(**cfg(b1_hello_O1__rss=115.0))
        rc, out, err = self.go("--corpus", "small")
        self.assertEqual(rc, 0, out + err)
        self.stub_cfg_write(**cfg(b1_hello_O1__rss=115.2))
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("rss_mb 115.2", out)

    def test_heap_peak_regression_fails_when_the_baseline_has_it(self):
        self.stub_cfg_write(**cfg(b3_x__heap=525001))      # +5.0002 %
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("heap_peak_bytes 525001", out)

    def test_decrease_never_fails(self):
        self.stub_cfg_write(**cfg(b3_x__arenas=1, b3_x__rss=1.0, b1_hello_O1__arenas=1, b1_hello_O1__rss=1.0))
        rc, out, err = self.go("--corpus", "small")
        self.assertEqual(rc, 0, out + err)


class RatchetRobustness(tm.Fixture):
    def snapshot(self):
        return self.baseline.read_bytes()

    def test_unchanged_baseline_file_is_not_rewritten(self):
        self.stub_cfg_write(**GOOD)
        before = self.snapshot()
        rc, out, err = self.go("--corpus", "small", "--update-baseline")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.snapshot(), before)

    def test_failed_compile_never_edits_or_drops_a_baseline_entry(self):
        self.stub_cfg_write(fail=True)
        before = self.snapshot()
        rc, out, _ = self.go("--corpus", "small", "--update-baseline")
        self.assertEqual(rc, 1)
        self.assertEqual(self.snapshot(), before)

    def test_missing_total_line_never_edits_the_baseline(self):
        self.stub_cfg_write(silent=True)
        before = self.snapshot()
        rc, _, _ = self.go("--corpus", "small", "--update-baseline")
        self.assertEqual(rc, 1)
        self.assertEqual(self.snapshot(), before)

    def test_only_restricts_measurement_and_update_to_the_named_workload(self):
        self.stub_cfg_write(**cfg(b3_x__arenas=1500000, b1_hello_O1__arenas=500000))
        rc, out, err = self.go("--corpus", "small", "--update-baseline", "--only", "b3_x")
        self.assertEqual(rc, 0, out + err)
        w = json.loads(self.baseline.read_text(encoding="utf-8"))["workloads"]
        self.assertEqual(w["b3_x"]["arenas_bytes"], 1500000)
        self.assertEqual(w["b1_hello_O1"]["arenas_bytes"], 1000000)     # not measured, not touched
        self.assertNotIn("| b1_hello_O1 |", out)

    def test_unknown_only_id_is_an_environment_error(self):
        self.stub_cfg_write(**GOOD)
        rc, _, err = self.go("--corpus", "small", "--only", "b9_nope")
        self.assertEqual(rc, 2)
        self.assertIn("unknown workload", err)

    def test_malformed_allow_raise_is_rejected_even_without_a_raise(self):
        self.stub_cfg_write(**GOOD)
        for bad in ("ADR-64", "adr-0064", "0064", "ADR-0064-x"):
            rc, _, err = self.go("--corpus", "small", "--update-baseline", "--allow-raise", bad)
            self.assertEqual(rc, 2, bad)

    def test_allow_raise_without_update_baseline_changes_nothing(self):
        self.stub_cfg_write(**cfg(b1_hello_O1__arenas=1100000))
        before = self.snapshot()
        rc, _, _ = self.go("--corpus", "small", "--allow-raise", "ADR-0064")
        self.assertEqual(rc, 1)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
