"""QA cross-checks of the memory-aware parallelism (T780 gate, adversarial tests added by axiom-qa).

Things the engineer's tests do not pin:
  - the *default* constants of the heavy-stage guard (10 minutes, 15 s poll, +10 %) exercised through the public
    entry points with a fake clock (the engineer's timeout test passes `max_wait_s=600` itself);
  - heavy_stage that times out proceeds (does not raise) and releases the lock;
  - randomised scheduler stress: budget never exceeded unless a single item is oversize, nothing deadlocks;
  - zero / negative budget (RAM probe says 0) does not deadlock;
  - corrupt `peaks.json`;
  - unknown RAM end-to-end (probe returns None): no memory line budget, runs, `-j` falls back to min(cpus, 8);
  - an axtest older than T780 (the copy at a fixed commit) sharing the cache dir keeps `peaks.json` unchanged and
    leaves a `durations.json` the new runner reads.
"""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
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
# Parent of the T780 commit: the last runner without peak support. A fixed hash, never `HEAD` (T797): HEAD records
# peaks too, so comparing against it compared two memory measurements.
PRE_T780_COMMIT = "c0aec7e2584f72afd323f8a76c5b1ef36c4a321e"
# Planted values no run of the stub programs produces: a runner that rewrites them is seen on every run.
FIXED_PEAKS = (b'{"schema": 1, "peak_mb": {"run/a.ax": 111.5, "run/b.ax": 222.5, "run/c.ax": 333.5, '
               b'"run/d.ax": 444.5, "run/not_in_this_tree.ax": 555.5}}\n')
FIXED_MS = 987654321


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def clock(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


class GuardDefaults(unittest.TestCase):
    def test_module_constants_match_the_task(self):
        self.assertEqual(bootstrap.HEAVY_WAIT_MAX_S, 600.0)       # "poll up to 10 minutes"
        self.assertEqual(bootstrap.HEAVY_POLL_S, 15.0)
        self.assertAlmostEqual(bootstrap.HEAVY_MARGIN, 1.10)      # "last recorded peak + 10 %"

    def test_wait_for_memory_defaults_time_out_after_ten_minutes(self):
        fc = FakeClock()
        logs = []
        r = bootstrap.wait_for_memory(6 * GB, "stage2-O1", log=logs.append, avail_fn=lambda: 1 * GB,
                                      sleep=fc.sleep, clock=fc.clock)          # no max_wait_s / poll_s
        self.assertEqual(r, "timeout")
        self.assertEqual(fc.t, 600.0)
        self.assertTrue(all(s <= 15.0 for s in fc.sleeps))
        self.assertEqual(sum(fc.sleeps), 600.0)
        self.assertTrue(logs[0].startswith("bootstrap: waiting for memory"))
        self.assertTrue(logs[-1].startswith("bootstrap: WARNING"))

    def test_heavy_stage_times_out_proceeds_and_releases(self):
        d = Path(tempfile.mkdtemp(prefix="memsched-qa-"))
        try:
            peaks = str(d / "p.json")
            bootstrap.record_stage_peak("stage2-O1", 5000 * MB, peaks)
            fc = FakeClock()
            logs = []
            with bootstrap.heavy_stage("stage2-O1", log=logs.append, avail_fn=lambda: 1 * GB, sleep=fc.sleep,
                                       clock=fc.clock, peaks_path=peaks) as g:
                self.assertEqual(g.wait_result, "timeout")             # entered the body: did not fail
            self.assertEqual(fc.t, 600.0)
            self.assertTrue(any("WARNING" in l for l in logs))
            self.assertTrue(any("heavy stage stage2-O1 starts" in l for l in logs))
            with bootstrap.heavy_stage("next", avail_fn=lambda: None, peaks_path=peaks):    # lock released
                pass
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_wait_recovers_when_memory_frees_midway(self):
        fc = FakeClock()
        state = {"v": 1 * GB}

        def avail():
            return state["v"] if fc.t < 100 else 9 * GB

        r = bootstrap.wait_for_memory(6 * GB, "k", log=lambda s: None, avail_fn=avail, sleep=fc.sleep,
                                      clock=fc.clock)
        self.assertEqual(r, "waited")
        self.assertLess(fc.t, 120)

    def test_garbage_ram_override_falls_back_to_the_probe(self):
        old = os.environ.get(bootstrap.AVAILABLE_RAM_ENV)
        try:
            os.environ[bootstrap.AVAILABLE_RAM_ENV] = "lots"
            v = bootstrap.available_physical_bytes()
            self.assertTrue(v is None or v > 16 * MB)
        finally:
            if old is None:
                os.environ.pop(bootstrap.AVAILABLE_RAM_ENV, None)
            else:
                os.environ[bootstrap.AVAILABLE_RAM_ENV] = old


class SchedulerStress(unittest.TestCase):
    def test_random_sets_respect_budget_and_terminate(self):
        rnd = random.Random(780)
        for trial in range(40):
            budget = rnd.choice([None, 1 * GB, 3 * GB, 6 * GB, 12 * GB])
            jobs = rnd.randint(1, 8)
            n = rnd.randint(0, 40)
            needs = [rnd.choice([0, 1 * MB, 50 * MB, 500 * MB, 1 * GB, 2 * GB, 5 * GB, 7 * GB]) for _ in range(n)]
            lock = threading.Lock()
            st = {"bytes": 0, "n": 0, "max_bytes": 0, "max_n": 0, "oversize_overlap": 0}

            def body(i):
                with lock:
                    st["bytes"] += needs[i]
                    st["n"] += 1
                    st["max_bytes"] = max(st["max_bytes"], st["bytes"])
                    st["max_n"] = max(st["max_n"], st["n"])
                    if budget is not None and needs[i] > budget and st["n"] != 1:
                        st["oversize_overlap"] += 1
                threading.Event().wait(0.002)
                with lock:
                    if budget is not None and needs[i] > budget and st["n"] != 1:
                        st["oversize_overlap"] += 1
                    st["bytes"] -= needs[i]
                    st["n"] -= 1
                return i

            sched = axtest.MemScheduler(budget, jobs)
            done = []
            t = threading.Thread(target=lambda: done.append(sched.run(list(range(n)), body, lambda i: needs[i])),
                                 daemon=True)
            t.start()
            t.join(60)
            self.assertFalse(t.is_alive(), "deadlock: trial %d budget %s jobs %d needs %s" % (trial, budget, jobs, needs))
            self.assertEqual(done[0], list(range(n)))
            self.assertLessEqual(st["max_n"], jobs)
            self.assertEqual(st["oversize_overlap"], 0)
            if budget is not None:
                # the only way to exceed the budget is a single oversize item running alone
                biggest = max(needs) if needs else 0
                self.assertLessEqual(st["max_bytes"], max(budget, biggest))
                if biggest <= budget:
                    self.assertLessEqual(st["max_bytes"], budget)

    def test_zero_and_negative_budget_do_not_deadlock(self):
        for budget in (0, -5):
            res = []
            sched = axtest.MemScheduler(budget, 4)
            t = threading.Thread(target=lambda: res.append(sched.run(list(range(10)), lambda i: i, lambda i: 1 * GB)),
                                 daemon=True)
            t.start()
            t.join(30)
            self.assertFalse(t.is_alive())
            self.assertEqual(res[0], list(range(10)))
            self.assertEqual(sched.max_running, 1)

    def test_default_jobs_with_zero_free_ram(self):
        self.assertEqual(axtest.default_jobs(0, 8), 1)
        self.assertEqual(axtest.memory_budget(0), 0)


class PeaksFile(unittest.TestCase):
    def test_corrupt_peaks_json_is_ignored_and_replaced(self):
        d = Path(tempfile.mkdtemp(prefix="memsched-qa-"))
        try:
            (d / "peaks.json").write_bytes(b"{ not json")
            self.assertEqual(axtest_cache.load_peaks(d), {})
            (d / "peaks.json").write_bytes(b"[1,2,3]")
            self.assertEqual(axtest_cache.load_peaks(d), {})
            axtest_cache.save_durations(d, {"run/a.ax": {"interp": 3}}, {"run/a.ax": 12.34})
            self.assertEqual(axtest_cache.load_peaks(d), {"run/a.ax": 12.3})
            axtest_cache.save_durations(d, {}, {"run/a.ax": 0})          # a zero measurement never clobbers
            self.assertEqual(axtest_cache.load_peaks(d), {"run/a.ax": 12.3})
        finally:
            shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(STUB.is_file(), "stub compiler missing")
class EndToEndSeams(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="memsched-qa-e2e-"))
        self.root = self.base / "root"
        (self.root / "tests" / "run").mkdir(parents=True)
        for n in ("a", "b", "c", "d"):
            (self.root / "tests" / "run" / (n + ".ax")).write_bytes(
                b"// test: run\n// modes: interp\n// stdout: ok\\n\n//@ out ok\\n\n")
        self.cache = self.base / "cache"

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def cmd(self, tools_dir, *extra):
        return [sys.executable, str(Path(tools_dir) / "axtest.py"), "--root", str(self.root), "--compiler", str(STUB),
                "--exe-suffix", ".py", "--cache-dir", str(self.cache), "--no-cache"] + list(extra)

    def test_unknown_ram_runs_with_cpu_cap_and_no_budget(self):
        code = ("import sys; sys.path.insert(0, %r); import axtest; axtest.available_ram_bytes = lambda: None; "
                "sys.exit(axtest.main(sys.argv[1:]))" % str(TOOLS))
        argv = self.cmd(TOOLS, "--json")[2:]
        p = subprocess.run([sys.executable, "-c", code] + argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        doc = json.loads(p.stdout.decode("utf-8"))
        err = p.stderr.decode("utf-8").splitlines()
        line = [l for l in err if l.startswith("axtest: -j")][0]
        self.assertIn("available RAM unknown", line)
        self.assertEqual(doc["memory"]["jobs"], min(os.cpu_count() or 1, 8))
        self.assertIsNone(doc["memory"]["budget_bytes"])
        self.assertEqual(doc["counts"]["fail"], 0)

    def test_zero_ram_does_not_hang(self):
        env = dict(os.environ)
        env[bootstrap.AVAILABLE_RAM_ENV] = "0"
        p = subprocess.run(self.cmd(TOOLS, "--json", "-j", "4"), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=env, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        doc = json.loads(p.stdout.decode("utf-8"))
        self.assertEqual(doc["memory"]["max_running"], 1)
        self.assertEqual(doc["memory"]["oversize_alone"], 4)

    def test_stdout_total_line_and_tests_prefix_filter(self):
        env = dict(os.environ)
        p = subprocess.run(self.cmd(TOOLS, "tests/run"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        out = p.stdout.decode("utf-8")
        self.assertTrue(out.rstrip().splitlines()[-1].startswith("TOTAL 4 PASS 4 FAIL 0"), out)
        self.assertNotIn("axtest: -j", out)                      # the budget line is stderr only

    def test_pre_t780_runner_sharing_the_cache_dir_keeps_peaks(self):
        """A snapshot taken earlier carries the old axtest: it rewrites durations.json but never peaks.json."""
        repo = TOOLS.parent
        old = self.base / "oldtools"
        old.mkdir()
        # every module from the same commit: nothing of today's tools is mixed into the old runner
        for name in ("axtest.py", "axtest_cache.py", "axtest_affected.py"):
            r = subprocess.run(["git", "show", "%s:tools/%s" % (PRE_T780_COMMIT, name)], cwd=str(repo),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if r.returncode != 0:
                self.skipTest("git show %s:tools/%s failed (shallow clone?)" % (PRE_T780_COMMIT[:8], name))
            self.assertNotIn(b"peaks.json", r.stdout, "%s is not a pre-T780 runner" % name)
            (old / name).write_bytes(r.stdout)
        env = dict(os.environ)
        env[bootstrap.AVAILABLE_RAM_ENV] = "8192"
        p1 = subprocess.run(self.cmd(TOOLS), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(p1.returncode, 0, p1.stderr.decode("utf-8", "replace"))
        if os.name == "nt":
            self.assertEqual(sorted(axtest_cache.load_peaks(self.cache)),
                             ["run/a.ax", "run/b.ax", "run/c.ax", "run/d.ax"])
        # replace the measurements by fixed data, so that nothing below depends on how much memory a run used
        (self.cache / "peaks.json").write_bytes(FIXED_PEAKS)
        dur1 = axtest_cache.load_durations(self.cache)
        self.assertEqual(sorted(dur1), ["run/a.ax", "run/b.ax", "run/c.ax", "run/d.ax"])
        planted = {tid: {label: FIXED_MS for label in labels} for tid, labels in dur1.items()}
        (self.cache / "durations.json").write_bytes(json.dumps({"schema": 1, "ids": planted}).encode("utf-8"))
        p2 = subprocess.run(self.cmd(old), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(p2.returncode, 0, p2.stderr.decode("utf-8", "replace"))
        self.assertTrue((self.cache / "peaks.json").is_file(), "the old runner removed peaks.json")
        self.assertEqual((self.cache / "peaks.json").read_bytes(), FIXED_PEAKS)
        dur2 = axtest_cache.load_durations(self.cache)
        self.assertEqual(sorted(dur2), sorted(dur1))
        for tid, labels in dur2.items():                      # the old runner really did rewrite the file
            self.assertEqual(sorted(labels), sorted(dur1[tid]))
            self.assertNotIn(FIXED_MS, labels.values(), tid)
        # and the new runner still reads the file the old one rewrote
        p3 = subprocess.run(self.cmd(TOOLS, "--progress"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(p3.returncode, 0, p3.stderr.decode("utf-8", "replace"))
        if os.name == "nt":
            prog = [l for l in p3.stderr.decode("utf-8").splitlines() if l.startswith("[")]
            self.assertTrue(prog and all("(recorded)" in l for l in prog), prog)


if __name__ == "__main__":
    unittest.main()
