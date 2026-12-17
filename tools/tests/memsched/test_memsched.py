"""Self-tests of the memory-aware parallelism of the harness (T780, ADR-0064 D6, REQ-OWNER-012).

Pure unit tests with synthetic peaks and fake RAM (no compiler, no multi-GB allocation):
  - the default `-j` formula of `axtest.default_jobs` (8 GB free -> 5, 2 GB -> 1, cpu and 8 caps, unknown RAM);
  - the memory-token scheduler `axtest.MemScheduler` (budget never exceeded on a synthetic set of one 5 GB test and
    many 50 MB tests on 8 GB; an oversize test runs alone; `-j` stays an upper bound; strict start order; errors);
  - the durations store (`peaks.json` next to durations.json, latest measurement wins, other keys kept);
  - the heavy-stage guard of `bootstrap.py` (no concurrent heavy stages, `waiting for memory` + poll + proceed);
  - one end-to-end run of the real runner with the stub compiler (budget line, stored and reused peaks).
Python 3 standard library only.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent.parent
sys.path.insert(0, str(TOOLS))
import axtest  # noqa: E402
import axtest_cache  # noqa: E402
import bootstrap  # noqa: E402

GB = 1 << 30
MB = 1 << 20
STUB = TOOLS / "tests" / "axtest" / "stubcc.py"


class JobsFormula(unittest.TestCase):
    def test_eight_gb_free_gives_five(self):
        self.assertEqual(axtest.default_jobs(8 * GB, 8), 5)

    def test_two_gb_free_gives_one(self):
        self.assertEqual(axtest.default_jobs(2 * GB, 8), 1)

    def test_at_least_one(self):
        self.assertEqual(axtest.default_jobs(0, 8), 1)
        self.assertEqual(axtest.default_jobs(100 * MB, 8), 1)
        self.assertEqual(axtest.default_jobs(8 * GB, 0), 1)

    def test_cpu_cap_and_eight_cap(self):
        self.assertEqual(axtest.default_jobs(64 * GB, 4), 4)
        self.assertEqual(axtest.default_jobs(64 * GB, 2), 2)
        self.assertEqual(axtest.default_jobs(64 * GB, 32), 8)
        self.assertEqual(axtest.default_jobs(64 * GB, 8), 8)

    def test_ram_term_is_floor_of_seventy_percent(self):
        self.assertEqual(axtest.default_jobs(10 * GB, 8), 7)       # exactly 7.0
        self.assertEqual(axtest.default_jobs(10 * GB - 1, 8), 6)   # just below
        self.assertEqual(axtest.default_jobs(12 * GB, 8), 8)       # 8.4 -> capped by 8
        self.assertEqual(axtest.default_jobs(16 * GB, 16), 8)

    def test_unknown_ram_has_no_memory_term(self):
        self.assertEqual(axtest.default_jobs(None, 8), 8)
        self.assertEqual(axtest.default_jobs(None, 3), 3)

    def test_budget(self):
        self.assertEqual(axtest.memory_budget(8 * GB), (8 * GB * 8) // 10)
        self.assertAlmostEqual(axtest.memory_budget(8 * GB) / GB, 6.4, places=3)
        self.assertIsNone(axtest.memory_budget(None))


class Tracker:
    """Wraps a test body: records the summed reserves of the concurrently running items, their count and order."""

    def __init__(self, needs, sleep_s=0.01):
        self.needs = needs
        self.sleep_s = sleep_s
        self.lock = threading.Lock()
        self.cur_bytes = 0
        self.cur_n = 0
        self.max_bytes = 0
        self.max_n = 0
        self.started = []
        self.alone_violation = []

    def __call__(self, item):
        need = self.needs[item]
        with self.lock:
            self.cur_bytes += need
            self.cur_n += 1
            self.max_bytes = max(self.max_bytes, self.cur_bytes)
            self.max_n = max(self.max_n, self.cur_n)
            self.started.append(item)
        time.sleep(self.sleep_s)
        with self.lock:
            self.cur_bytes -= need
            self.cur_n -= 1
        return item


class Scheduler(unittest.TestCase):
    def run_set(self, needs, budget, jobs, sleep_s=0.01):
        items = list(range(len(needs)))
        tr = Tracker(needs, sleep_s)
        sched = axtest.MemScheduler(budget, jobs)
        res = sched.run(items, tr, lambda i: needs[i])
        self.assertEqual(res, items)                    # results come back in item order
        self.assertEqual(sorted(tr.started), items)     # every item ran exactly once
        return sched, tr

    def test_one_5gb_and_many_50mb_on_8gb_never_exceed_the_budget(self):
        budget = axtest.memory_budget(8 * GB)           # 6.4 GB
        needs = [5 * GB] + [50 * MB] * 60 + [5 * GB] + [50 * MB] * 40
        sched, tr = self.run_set(needs, budget, jobs=8, sleep_s=0.02)
        self.assertLessEqual(tr.max_bytes, budget)
        self.assertLessEqual(sched.max_bytes, budget)
        self.assertGreater(tr.max_n, 1)                 # small tests did run beside the big one
        self.assertEqual(sched.oversize_alone, 0)       # 5 GB fits the 6.4 GB budget: nothing is "oversize"

    def test_two_5gb_tests_do_not_overlap_on_8gb(self):
        budget = axtest.memory_budget(8 * GB)
        sched, tr = self.run_set([5 * GB, 5 * GB, 5 * GB], budget, jobs=3, sleep_s=0.03)
        self.assertEqual(tr.max_n, 1)                   # 5 + 5 > 6.4 GB: strictly one at a time
        self.assertLessEqual(tr.max_bytes, 5 * GB)

    def test_oversize_test_runs_alone(self):
        budget = axtest.memory_budget(8 * GB)           # 6.4 GB; the 7 GB test is larger than the budget
        needs = [50 * MB] * 6 + [7 * GB] + [50 * MB] * 6
        items = list(range(len(needs)))
        alone = []
        lock = threading.Lock()
        state = {"n": 0}

        def body(i):
            with lock:
                state["n"] += 1
                if i == 6:
                    alone.append(state["n"])            # how many items run when the big one has started
            time.sleep(0.03)
            with lock:
                if i == 6 and state["n"] != 1:
                    alone.append(-state["n"])           # someone else started while it was running
                state["n"] -= 1
            return i

        sched = axtest.MemScheduler(budget, 4)
        sched.run(items, body, lambda i: needs[i])
        self.assertEqual(alone, [1], "the oversize test must see itself as the only running test")
        self.assertEqual(sched.oversize_alone, 1)

    def test_explicit_jobs_is_an_upper_bound(self):
        sched, tr = self.run_set([10 * MB] * 30, axtest.memory_budget(64 * GB), jobs=2, sleep_s=0.01)
        self.assertLessEqual(tr.max_n, 2)
        self.assertEqual(tr.max_n, 2)                   # ... and it is reached when memory allows

    def test_no_budget_means_only_jobs_bounds(self):
        sched, tr = self.run_set([5 * GB] * 12, None, jobs=3, sleep_s=0.02)
        self.assertEqual(tr.max_n, 3)

    def test_zero_reserve_items_do_not_count(self):
        sched, tr = self.run_set([0] * 20 + [5 * GB], axtest.memory_budget(8 * GB), jobs=4)
        self.assertLessEqual(sched.max_bytes, 5 * GB)

    def test_items_start_in_the_given_order(self):
        needs = [3 * GB, 3 * GB, 1 * MB, 1 * MB, 3 * GB]
        sched, tr = self.run_set(needs, axtest.memory_budget(8 * GB), jobs=5, sleep_s=0.03)
        self.assertEqual(tr.started, sorted(tr.started))   # strict FIFO: a heavy test is never starved

    def test_jobs_one_is_sequential(self):
        sched, tr = self.run_set([1 * MB] * 10, axtest.memory_budget(8 * GB), jobs=1)
        self.assertEqual(tr.max_n, 1)
        self.assertEqual(tr.started, list(range(10)))

    def test_empty_and_error(self):
        self.assertEqual(axtest.MemScheduler(1 * GB, 2).run([], lambda x: x, lambda x: 0), [])

        def boom(i):
            if i == 3:
                raise ValueError("boom")
            time.sleep(0.005)
            return i

        with self.assertRaises(ValueError):
            axtest.MemScheduler(1 * GB, 3).run(list(range(10)), boom, lambda i: 1 * MB)

    def test_reserve_bytes_sources(self):
        class P:
            pass

        class T:
            id = "run/a.ax"

        p = P()
        p.test = T()
        p.rec = None
        p.verify = False
        self.assertEqual(axtest.reserve_bytes(p, {}), (1 * GB, "unknown"))
        self.assertEqual(axtest.reserve_bytes(p, {"run/a.ax": 123.5}), (int(123.5 * MB), "recorded"))
        p.rec = {"x": 1}
        self.assertEqual(axtest.reserve_bytes(p, {"run/a.ax": 123.5}), (0, "cached"))
        p.verify = True                                  # a verification re-run is a fresh run
        self.assertEqual(axtest.reserve_bytes(p, {"run/a.ax": 123.5})[1], "recorded")
        p.verify = False
        self.assertEqual(axtest.reserve_bytes(p, {}, fresh=True), (1 * GB, "unknown"))

    def test_mem_line(self):
        line = axtest.mem_line(5, False, 8 * GB, 8, axtest.memory_budget(8 * GB))
        self.assertIn("-j 5", line)
        self.assertIn("memory budget 6.4 GB", line)
        self.assertIn("default", line)
        self.assertIn("explicit upper bound", axtest.mem_line(2, True, 8 * GB, 8, axtest.memory_budget(8 * GB)))
        self.assertIn("unknown", axtest.mem_line(8, False, None, 8, None))


class DurationsStore(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="memsched-"))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_peaks_roundtrip_and_latest_wins(self):
        axtest_cache.save_durations(self.d, {"run/a.ax": {"interp": 10}}, {"run/a.ax": 300.0})
        self.assertEqual(axtest_cache.load_peaks(self.d), {"run/a.ax": 300.0})
        self.assertEqual(axtest_cache.load_durations(self.d), {"run/a.ax": {"interp": 10}})
        axtest_cache.save_durations(self.d, {"run/b.ax": {"native": 5}}, {"run/a.ax": 120.0, "run/b.ax": 40.0})
        self.assertEqual(axtest_cache.load_peaks(self.d), {"run/a.ax": 120.0, "run/b.ax": 40.0})   # replaced, not max
        self.assertEqual(sorted(axtest_cache.load_durations(self.d)), ["run/a.ax", "run/b.ax"])
        # durations-only updates keep the peaks
        axtest_cache.save_durations(self.d, {"run/a.ax": {"interp": 11}})
        self.assertEqual(axtest_cache.load_peaks(self.d), {"run/a.ax": 120.0, "run/b.ax": 40.0})
        self.assertEqual(axtest_cache.id_duration_ms(axtest_cache.load_durations(self.d), "run/a.ax"), 11)
        # an older runner rewriting durations.json from scratch does not touch the peaks
        (self.d / "durations.json").write_text(json.dumps({"schema": 1, "ids": {}}), encoding="utf-8")
        self.assertEqual(axtest_cache.load_peaks(self.d), {"run/a.ax": 120.0, "run/b.ax": 40.0})

    def test_old_file_without_peaks_and_garbage(self):
        (self.d / "durations.json").write_text(json.dumps({"schema": 1, "ids": {"x": {"-": 1}}}), encoding="utf-8")
        self.assertEqual(axtest_cache.load_peaks(self.d), {})
        axtest_cache.save_durations(self.d, {"x": {"-": 2}})
        self.assertFalse((self.d / "peaks.json").exists())
        (self.d / "peaks.json").write_text(json.dumps({"schema": 1, "peak_mb": {"a": "zz", "b": -1, "c": 7}}),
                                           encoding="utf-8")
        self.assertEqual(axtest_cache.load_peaks(self.d), {"c": 7.0})


class HeavyStageGuard(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="memsched-"))
        self.peaks = str(self.d / "stage-peaks.json")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_available_ram_override(self):
        old = os.environ.get(bootstrap.AVAILABLE_RAM_ENV)
        try:
            os.environ[bootstrap.AVAILABLE_RAM_ENV] = "8192"
            self.assertEqual(bootstrap.available_physical_bytes(), 8 * GB)
        finally:
            if old is None:
                os.environ.pop(bootstrap.AVAILABLE_RAM_ENV, None)
            else:
                os.environ[bootstrap.AVAILABLE_RAM_ENV] = old

    def test_real_probe_is_plausible(self):
        old = os.environ.pop(bootstrap.AVAILABLE_RAM_ENV, None)
        try:
            v = bootstrap.available_physical_bytes()
        finally:
            if old is not None:
                os.environ[bootstrap.AVAILABLE_RAM_ENV] = old
        if v is not None:
            self.assertGreater(v, 16 * MB)

    def test_enough_memory_does_not_wait(self):
        logs = []
        r = bootstrap.wait_for_memory(5 * GB, "stage2-O1", log=logs.append, avail_fn=lambda: 8 * GB,
                                      sleep=lambda s: self.fail("must not sleep"))
        self.assertEqual(r, "ok")
        self.assertEqual(logs, [])

    def test_waits_logs_then_proceeds(self):
        logs = []
        clock = {"t": 0.0}
        avail = {"v": 2 * GB}

        def sleep(s):
            clock["t"] += s
            if clock["t"] >= 45:
                avail["v"] = 9 * GB                     # memory frees up after 45 s

        r = bootstrap.wait_for_memory(5 * GB, "stage2-O1", log=logs.append, avail_fn=lambda: avail["v"],
                                      sleep=sleep, clock=lambda: clock["t"], max_wait_s=600, poll_s=15)
        self.assertEqual(r, "waited")
        self.assertIn("waiting for memory", logs[0])
        self.assertIn("stage2-O1", logs[0])
        self.assertLessEqual(clock["t"], 60)

    def test_timeout_proceeds_with_a_warning_and_never_raises(self):
        logs = []
        clock = {"t": 0.0}

        def sleep(s):
            clock["t"] += s

        r = bootstrap.wait_for_memory(5 * GB, "stage3-O1", log=logs.append, avail_fn=lambda: 1 * GB,
                                      sleep=sleep, clock=lambda: clock["t"], max_wait_s=600, poll_s=15)
        self.assertEqual(r, "timeout")
        self.assertAlmostEqual(clock["t"], 600, delta=1)           # polled for ten minutes, no more
        self.assertIn("waiting for memory", logs[0])
        self.assertTrue(any("WARNING" in l for l in logs))

    def test_unknown_ram_never_waits(self):
        self.assertEqual(bootstrap.wait_for_memory(5 * GB, "x", log=lambda s: None, avail_fn=lambda: None,
                                                   sleep=lambda s: self.fail("sleep")), "ok")

    def test_stage_peak_record_and_threshold(self):
        bootstrap.record_stage_peak("stage2-O1", 5100 * MB, self.peaks)
        bootstrap.record_stage_peak("stub", 30 * MB, self.peaks)           # a stub compiler is not recorded
        self.assertEqual(bootstrap.load_stage_peaks(self.peaks), {"stage2-O1": 5100 * MB})
        bootstrap.record_stage_peak("stage2-O1", 4000 * MB, self.peaks)    # latest wins
        self.assertEqual(bootstrap.load_stage_peaks(self.peaks), {"stage2-O1": 4000 * MB})

    def test_guard_uses_last_peak_plus_ten_percent(self):
        bootstrap.record_stage_peak("stage2-O1", 5000 * MB, self.peaks)
        logs = []
        # 5400 MB free: needs 5500 MB (5000 + 10 %) -> waits; 5600 MB free -> does not
        clock = {"t": 0.0}
        for free_mb, expect in ((5400, "timeout"), (5600, "ok")):
            clock["t"] = 0.0
            logs[:] = []
            g = bootstrap.heavy_stage("stage2-O1", log=logs.append, avail_fn=lambda f=free_mb: f * MB,
                                      sleep=lambda s: clock.__setitem__("t", clock["t"] + s),
                                      clock=lambda: clock["t"], peaks_path=self.peaks, max_wait_s=60, poll_s=15)
            with g:
                self.assertEqual(g.wait_result, expect)
            self.assertEqual(any("waiting for memory" in l for l in logs), expect == "timeout")

    def test_heavy_stages_never_run_concurrently(self):
        with bootstrap.heavy_stage("a", avail_fn=lambda: None, peaks_path=self.peaks):
            with self.assertRaises(AssertionError) as cm:
                with bootstrap.heavy_stage("b", avail_fn=lambda: None, peaks_path=self.peaks):
                    pass
            self.assertIn("never run concurrently", str(cm.exception))
            # a second thread is refused too, not queued
            box = []

            def other():
                try:
                    with bootstrap.heavy_stage("c", avail_fn=lambda: None, peaks_path=self.peaks):
                        box.append("ran")
                except AssertionError:
                    box.append("refused")

            t = threading.Thread(target=other)
            t.start()
            t.join()
            self.assertEqual(box, ["refused"])
        with bootstrap.heavy_stage("d", avail_fn=lambda: None, peaks_path=self.peaks):    # released afterwards
            pass

    def test_guard_released_after_an_exception(self):
        with self.assertRaises(RuntimeError):
            with bootstrap.heavy_stage("a", avail_fn=lambda: None, peaks_path=self.peaks):
                raise RuntimeError("compile failed")
        with bootstrap.heavy_stage("b", avail_fn=lambda: None, peaks_path=self.peaks):
            pass

    def test_run_stage_build_uses_the_guard(self):
        """run_stage_build (every self-build stage) goes through heavy_stage: a stage started while another
        heavy stage runs is an assertion failure, and a normal stage leaves the lock free."""
        with bootstrap.heavy_stage("outer", avail_fn=lambda: None, peaks_path=self.peaks):
            with self.assertRaises(AssertionError):
                bootstrap.run_stage_build("stageX", sys.executable, "-c", str(self.d / "o.exe"), str(self.d), 1,
                                          "O1", False, str(self.d), dict(os.environ))
        r = bootstrap.run_stage_build("stageX", sys.executable, "-V", str(self.d / "o.exe"), str(self.d), 1,
                                      "O1", False, str(self.d), dict(os.environ))
        self.assertIn("rc", r)
        with bootstrap.heavy_stage("after", avail_fn=lambda: None, peaks_path=self.peaks):
            pass


@unittest.skipUnless(STUB.is_file(), "stub compiler of the axtest self-tests missing")
class EndToEnd(unittest.TestCase):
    """The real runner with the stub compiler: the budget line, `peak_mb` stored per id, and a second run that
    reserves the stored peaks (shown by --progress)."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="memsched-e2e-"))
        self.root = self.base / "root"
        (self.root / "tests" / "run").mkdir(parents=True)
        for n in ("a", "b", "c"):
            (self.root / "tests" / "run" / (n + ".ax")).write_bytes(
                b"// test: run\n// modes: interp\n// stdout: ok\\n\n//@ out ok\\n\n")
        self.cache = self.base / "cache"

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def run_axtest(self, *args, ram_mb="8192"):
        env = dict(os.environ)
        env[bootstrap.AVAILABLE_RAM_ENV] = ram_mb
        cmd = [sys.executable, str(TOOLS / "axtest.py"), "--root", str(self.root), "--compiler", str(STUB),
               "--exe-suffix", ".py", "--cache-dir", str(self.cache), "--no-cache", "--progress", "--json"]
        cmd += list(args)
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        return p, json.loads(p.stdout.decode("utf-8")), p.stderr.decode("utf-8").splitlines()

    def test_budget_line_stored_peaks_and_reuse(self):
        p, doc, err = self.run_axtest()
        self.assertEqual(p.returncode, 0, err)
        line = [l for l in err if l.startswith("axtest: -j")]
        self.assertEqual(len(line), 1, err)
        self.assertIn("-j 5 ", line[0])                           # 8 GB free -> -j 5
        self.assertIn("memory budget 6.4 GB", line[0])
        self.assertEqual(doc["memory"]["jobs"], 5)
        self.assertEqual(doc["memory"]["budget_bytes"], 8 * GB * 8 // 10)
        prog = [l for l in err if l.startswith("[")]
        self.assertTrue(all("reserved 1024 MB (unknown)" in l for l in prog), prog)
        peaks = axtest_cache.load_peaks(self.cache)
        if os.name == "nt":                                       # the peak query is a Win32 call
            self.assertEqual(sorted(peaks), ["run/a.ax", "run/b.ax", "run/c.ax"])
            self.assertTrue(all(v > 1 for v in peaks.values()), peaks)
            p2, doc2, err2 = self.run_axtest()
            prog2 = [l for l in err2 if l.startswith("[")]
            self.assertTrue(all("(recorded)" in l and "(unknown)" not in l for l in prog2), prog2)
            self.assertTrue(all(r["peak_mb"] > 0 for r in doc2["results"]))
            self.assertLess(doc2["memory"]["max_reserved_bytes"], 1 * GB * 3)

    def test_explicit_j_is_an_upper_bound_and_fake_small_ram(self):
        p, doc, err = self.run_axtest("-j", "2", ram_mb="2048")
        line = [l for l in err if l.startswith("axtest: -j")][0]
        self.assertIn("-j 2 (explicit upper bound", line)
        self.assertLessEqual(doc["memory"]["max_running"], 2)
        # 2 GB free: budget 1.6 GB, unknown peak 1 GB each -> never two at once
        self.assertEqual(doc["memory"]["max_running"], 1)
        p, doc, err = self.run_axtest(ram_mb="2048")
        self.assertIn("-j 1 (default", [l for l in err if l.startswith("axtest: -j")][0])


if __name__ == "__main__":
    unittest.main()
