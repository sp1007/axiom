"""Self-tests of tools/memgate.py (T781): parsing, tolerances, cap selection, ratchet-only update, fake-mode mutation
proof and a stub-compiler end-to-end run. Python 3 standard library only."""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
import memgate  # noqa: E402

TOTAL_LINE = ("mem: total arenas=261665 lex=24 parse=83817 resolve=9968 hir=100391 mir=15714 backend=22419 thir=18806 "
              "sess=4508 proj=6018 ws_peak=11.7 commit_peak=2.4 peak_rss=11.7")

BASE = {
    "b1_hello_O1": {"arenas_bytes": 1000000, "rss_mb": 100.0},
    "b3_x": {"arenas_bytes": 2000000, "heap_peak_bytes": 500000, "rss_mb": 400.0},
}

CORPUS = {"schema": 1, "workloads": [
    {"id": "b1_hello_O1", "tier": "small", "kind": "compile", "src": "tests/perf/memory/hello.ax", "opt": "O1"},
    {"id": "b3_x", "tier": "small", "kind": "compile", "src": "tests/perf/memory/hello.ax", "opt": "O0"},
    {"id": "b5_self", "tier": "full", "kind": "buildlog", "log_opt": "O1", "stages": ["SEED-A", "STAGE2", "STAGE3"]},
]}

CAPS = {"schema": 1, "active": "M0", "always": {"b5_axiom": {"rss_mb": 4608}},
        "milestones": {"M0": {}, "M1": {"b3_x": {"rss_mb": 256}}, "M2": {"b3_x": {"rss_mb": 128}, "b5_self": {"rss_mb": 1024}}}}


def run_main(args, env=None):
    """memgate.main(args) -> (rc, stdout, stderr); `env` entries are set for the call."""
    old = {k: os.environ.get(k) for k in (env or {})}
    os.environ.update(env or {})
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = memgate.main(args)
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return rc, out.getvalue(), err.getvalue()


class Parsing(unittest.TestCase):
    def test_total_line(self):
        n = memgate.parse_mem_total("noise\nmem: build arenas=1 x=2\n" + TOTAL_LINE + "\n")
        self.assertEqual(n["arenas_bytes"], 261665)
        self.assertEqual(n["rss_mb"], 11.7)
        self.assertEqual(n["ws_mb"], 11.7)
        self.assertEqual(n["commit_mb"], 2.4)
        self.assertNotIn("heap_peak_bytes", n)

    def test_total_line_with_heap_fields(self):
        n = memgate.parse_mem_total(TOTAL_LINE.replace(" ws_peak", " heap_live=77 heap_peak=99 ws_peak"))
        self.assertEqual((n["heap_live_bytes"], n["heap_peak_bytes"]), (77, 99))

    def test_rss_falls_back_to_max_of_os_fields(self):
        n = memgate.parse_mem_total("mem: total arenas=5 ws_peak=3.0 commit_peak=9.5", "windows-x86_64")
        self.assertEqual(n["rss_mb"], 9.5)

    def test_linux_rss_is_peak_resident_not_virtual_size(self):
        # T651r: on Linux commit_peak is VmPeak (virtual size incl. the 64 MB stack reserve that is
        # never resident); the RSS metric is ws_peak (VmHWM). Windows keeps max(ws, commit).
        line = "mem: total arenas=5 ws_peak=6.6 commit_peak=74.3 peak_rss=74.3"
        self.assertEqual(memgate.parse_mem_total(line, "linux-x86_64")["rss_mb"], 6.6)
        self.assertEqual(memgate.parse_mem_total(line, "windows-x86_64")["rss_mb"], 74.3)

    def test_no_total_line(self):
        self.assertIsNone(memgate.parse_mem_total("mem: build arenas=1\n"))
        self.assertIsNone(memgate.parse_mem_total(""))

    LOG = (
        "STAGE1 OK: C:\\x\\axiomc1.exe (45279744 bytes, sha256=bc, wall=235.88s, peak_ws=3633.6MB, peak_commit=4018.9MB)\n"
        "SEED-A (O1) OK: C:\\x\\a.exe [dir=C:\\x] (1 bytes, sha256=af, wall=331.84s, peak_ws=5102.0MB, peak_commit=5151.5MB)\n"
        "STAGE2 (O1) OK: C:\\x\\b.exe [dir=C:\\x] (1 bytes, sha256=af, wall=325.42s, peak_ws=5099.5MB, peak_commit=5160.0MB)\n"
        "STAGE3 (O1) OK: C:\\x\\c.exe [dir=C:\\x] (1 bytes, sha256=af, wall=321.58s, peak_ws=5103.2MB, peak_commit=5150.7MB)\n"
        "STAGE2 (O0) OK: C:\\x\\d.exe [dir=C:\\x] (1 bytes, sha256=af, wall=1.0s, peak_ws=5240.0MB, peak_commit=5500.0MB)\n"
        "STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s)\n")

    def test_build_log(self):
        recs = memgate.parse_build_log(self.LOG)
        self.assertEqual([(r["stage"], r["opt"]) for r in recs],
                         [("STAGE1", None), ("SEED-A", "O1"), ("STAGE2", "O1"), ("STAGE3", "O1"), ("STAGE2", "O0")])
        self.assertEqual(recs[0]["rss_mb"], 4018.9)

    def test_b5_picks_max_rss_of_the_named_stages_and_opt(self):
        recs = memgate.parse_build_log(self.LOG)
        wl = {"stages": ["SEED-A", "STAGE2", "STAGE3"], "log_opt": "O1"}
        m = memgate.b5_measurement(recs, wl)
        self.assertEqual(m["rss_mb"], 5160.0)
        self.assertEqual(m["source"], "STAGE2 (O1)")
        m0 = memgate.b5_measurement(recs, {"stages": ["STAGE1"], "log_opt": None})
        self.assertEqual(m0["rss_mb"], 4018.9)
        self.assertIsNone(memgate.b5_measurement(recs, {"stages": ["STAGE3"], "log_opt": "O0"}))


class Compare(unittest.TestCase):
    def one(self, measured, base=None, caps=None):
        rows = memgate.compare({"b1_hello_O1": measured}, base or BASE, caps or {})
        return rows[0]

    def test_exact_baseline_passes(self):
        self.assertEqual(self.one({"arenas_bytes": 1000000, "rss_mb": 100.0})["status"], "PASS")

    def test_deterministic_tolerance_two_percent(self):
        self.assertEqual(self.one({"arenas_bytes": 1010000})["status"], "PASS")          # +1 %
        self.assertEqual(self.one({"arenas_bytes": 1020000})["status"], "PASS")          # exactly +2 %
        self.assertEqual(self.one({"arenas_bytes": 1020001})["status"], "FAIL")
        r = self.one({"arenas_bytes": 1050000})                                          # +5 %
        self.assertEqual(r["status"], "FAIL")
        self.assertIn("arenas_bytes", r["problems"][0])

    def test_rss_tolerance_fifteen_percent(self):
        self.assertEqual(self.one({"rss_mb": 110.0})["status"], "PASS")                  # +10 %
        self.assertEqual(self.one({"rss_mb": 115.0})["status"], "PASS")                  # exactly +15 %
        self.assertEqual(self.one({"rss_mb": 120.0})["status"], "FAIL")                  # +20 %
        self.assertEqual(self.one({"rss_mb": 50.0})["status"], "PASS")                   # an improvement

    def test_heap_peak_is_deterministic_class(self):
        rows = memgate.compare({"b3_x": {"heap_peak_bytes": 510001}}, BASE, {})
        self.assertEqual(rows[0]["status"], "FAIL")
        rows = memgate.compare({"b3_x": {"heap_peak_bytes": 510000}}, BASE, {})
        self.assertEqual(rows[0]["status"], "PASS")

    def test_key_without_baseline_is_a_note_not_a_failure(self):
        r = self.one({"arenas_bytes": 1000000, "heap_peak_bytes": 123})
        self.assertEqual(r["status"], "PASS")
        self.assertTrue(any("heap_peak_bytes has no baseline" in n for n in r["notes"]))

    def test_missing_workload_baseline_fails(self):
        rows = memgate.compare({"b9_new": {"arenas_bytes": 1, "rss_mb": 1.0}}, BASE, {})
        self.assertEqual(rows[0]["status"], "FAIL")
        self.assertIn("no baseline entry", rows[0]["problems"][0])

    def test_error_measurement_fails(self):
        r = self.one({"error": "boom"})
        self.assertEqual(r["status"], "FAIL")
        self.assertIn("boom", r["problems"][0])

    def test_cap_applies_even_when_ratchet_passes(self):
        r = self.one({"arenas_bytes": 1000000, "rss_mb": 100.0}, caps={"b1_hello_O1": {"rss_mb": 90}})
        self.assertEqual(r["status"], "FAIL")
        self.assertIn("cap", r["problems"][0])
        r = self.one({"arenas_bytes": 1000000, "rss_mb": 100.0}, caps={"b1_hello_O1": {"rss_mb": 100}})
        self.assertEqual(r["status"], "PASS")


class Caps(unittest.TestCase):
    def test_m0_has_only_always_caps(self):
        ms, m = memgate.active_caps(CAPS, None)
        self.assertEqual(ms, "M0")
        self.assertEqual(m, {"b5_axiom": {"rss_mb": 4608}})

    def test_milestone_override_and_active_key(self):
        ms, m = memgate.active_caps(CAPS, "M1")
        self.assertEqual(m["b3_x"], {"rss_mb": 256})
        self.assertEqual(m["b5_axiom"], {"rss_mb": 4608})
        caps = dict(CAPS, active="M2")
        ms, m = memgate.active_caps(caps, None)
        self.assertEqual(ms, "M2")
        self.assertEqual(m["b5_self"], {"rss_mb": 1024})
        self.assertEqual(m["b5_axiom"], {"rss_mb": 4608})   # `always` stays in force
        self.assertEqual(m["b3_x"], {"rss_mb": 128})

    def test_unknown_milestone(self):
        with self.assertRaises(memgate.MemgateError):
            memgate.active_caps(CAPS, "M9")

    def test_shipped_files_are_consistent(self):
        root = TOOLS.parent
        corpus = json.loads((root / "tests/perf/memory/corpus.json").read_text(encoding="utf-8"))
        caps = json.loads((root / "tests/perf/memory/caps.json").read_text(encoding="utf-8"))
        ids = {w["id"] for w in corpus["workloads"]}
        self.assertEqual(sorted(w["id"] for w in corpus["workloads"] if w["tier"] == "small"),
                         ["b1_hello_O0", "b1_hello_O1", "b2_json_fmt_O1", "b3_intrinsic_ops_O1", "b4_gen_large_O1"])
        self.assertIn("b5_selfbuild_O1", ids)
        self.assertIn(caps["active"], caps["milestones"])
        for src in [caps["always"]] + list(caps["milestones"].values()):
            self.assertLessEqual(set(src), ids)
        for w in corpus["workloads"]:
            if "src" in w:
                self.assertTrue((root / w["src"]).is_file(), w["src"])


class Update(unittest.TestCase):
    def test_lowers_deterministic_any_decrease_and_keeps_increase(self):
        m = {"b1_hello_O1": {"arenas_bytes": 999999, "rss_mb": 100.0},
             "b3_x": {"arenas_bytes": 2100000, "heap_peak_bytes": 400000, "rss_mb": 410.0}}
        new, ch = memgate.update_baseline({"workloads": BASE}, m, None)
        self.assertEqual(new["workloads"]["b1_hello_O1"]["arenas_bytes"], 999999)
        self.assertEqual(new["workloads"]["b3_x"]["arenas_bytes"], 2000000)    # grew: not raised
        self.assertEqual(new["workloads"]["b3_x"]["heap_peak_bytes"], 400000)
        self.assertEqual(new["workloads"]["b3_x"]["rss_mb"], 400.0)
        self.assertEqual(sorted((c[0], c[1]) for c in ch), [("b1_hello_O1", "arenas_bytes"), ("b3_x", "heap_peak_bytes")])
        self.assertNotIn("raised", new)

    def test_rss_lowered_only_beyond_five_percent(self):
        new, ch = memgate.update_baseline({"workloads": BASE}, {"b1_hello_O1": {"rss_mb": 96.0}}, None)
        self.assertEqual(new["workloads"]["b1_hello_O1"]["rss_mb"], 100.0)
        self.assertEqual(ch, [])
        new, ch = memgate.update_baseline({"workloads": BASE}, {"b1_hello_O1": {"rss_mb": 94.0}}, None)
        self.assertEqual(new["workloads"]["b1_hello_O1"]["rss_mb"], 94.0)

    def test_records_numbers_without_baseline(self):
        new, ch = memgate.update_baseline({"workloads": {}}, {"b2": {"arenas_bytes": 7, "rss_mb": 3.5}}, None)
        self.assertEqual(new["workloads"]["b2"], {"arenas_bytes": 7, "rss_mb": 3.5})
        self.assertTrue(all(c[4] == "recorded" for c in ch))

    def test_does_not_mutate_the_input(self):
        base = {"workloads": json.loads(json.dumps(BASE))}
        memgate.update_baseline(base, {"b1_hello_O1": {"arenas_bytes": 1}}, None)
        self.assertEqual(base["workloads"], BASE)

    def test_raise_needs_an_existing_adr(self):
        m = {"b1_hello_O1": {"arenas_bytes": 1500000}}
        with self.assertRaises(memgate.MemgateError):
            memgate.update_baseline({"workloads": BASE}, m, "not-an-adr")
        with self.assertRaises(memgate.MemgateError):
            memgate.update_baseline({"workloads": BASE}, m, "ADR-9999", lambda a: False)
        new, ch = memgate.update_baseline({"workloads": BASE}, m, "ADR-0064", lambda a: True)
        self.assertEqual(new["workloads"]["b1_hello_O1"]["arenas_bytes"], 1500000)
        self.assertEqual(new["raised"][0]["adr"], "ADR-0064")
        self.assertEqual((new["raised"][0]["from"], new["raised"][0]["to"]), (1000000, 1500000))
        self.assertIn("RAISED", ch[0][4])

    def test_error_measurements_are_ignored(self):
        new, ch = memgate.update_baseline({"workloads": BASE}, {"b1_hello_O1": {"error": "x"}}, None)
        self.assertEqual(new["workloads"], BASE)


class Fixture(unittest.TestCase):
    """A temporary repository root with corpus/caps/baseline and a stub compiler."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="memgate-test-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        mem = self.tmp / "tests" / "perf" / "memory"
        mem.mkdir(parents=True)
        (mem / "hello.ax").write_text("fn main() -> i32 { 0 }\n", encoding="utf-8")
        (mem / "corpus.json").write_text(json.dumps(CORPUS), encoding="utf-8")
        (mem / "caps.json").write_text(json.dumps(CAPS), encoding="utf-8")
        self.baseline = mem / "baseline.json"
        self.baseline.write_text(json.dumps({"schema": 1, "workloads": BASE}), encoding="utf-8")
        (self.tmp / "spec" / "decisions").mkdir(parents=True)
        (self.tmp / "spec" / "decisions" / "ADR-0064-x.md").write_text("x", encoding="utf-8")
        self.stub = self.tmp / "stubc.py"
        self.stub_cfg = self.tmp / "stub.json"
        self.stub.write_text(STUB, encoding="utf-8")

    def stub_cfg_write(self, **cfg):
        self.stub_cfg.write_text(json.dumps(cfg), encoding="utf-8")

    def go(self, *args, env=None):
        # The fixture numbers are the Windows reference; platform tests pass --platform explicitly.
        return run_main(["--root", str(self.tmp), "--launcher", sys.executable, "--compiler", str(self.stub),
                         "--runs", "2", "--platform", "windows-x86_64", *args], env)


STUB = '''
import json, os, sys
cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stub.json")))
src = [a for a in sys.argv[1:] if a.endswith(".ax")][-1]
opt = [a for a in sys.argv[1:] if a in ("-O0", "-O1")][-1][1:]
if "--mem-report" not in sys.argv:
    sys.exit(3)
if cfg.get("fail"):
    sys.stderr.write("error: stub failure\\n")
    sys.exit(1)
if cfg.get("silent"):
    sys.exit(0)
wid = "b3_x" if opt == "O0" else "b1_hello_O1"
c = cfg[wid]
counter = os.path.join(os.path.dirname(os.path.abspath(__file__)), "count_" + wid)
n = int(open(counter).read()) if os.path.exists(counter) else 0
open(counter, "w").write(str(n + 1))
arenas = c["arenas"] + (n * cfg.get("jitter", 0))
rss = c["rss"] + (n % 2) * 3.0
heap = (" heap_live=1 heap_peak=%d" % c["heap"]) if "heap" in c else ""
print("mem: build arenas=1 ws_peak=1.0 commit_peak=1.0")
print("mem: total arenas=%d%s ws_peak=%.1f commit_peak=1.0 peak_rss=%.1f" % (arenas, heap, rss, rss))
'''


class FakeMode(Fixture):
    def verdict(self, det=0, rss=0, *extra):
        return self.go("--corpus", "small", "--fake", *extra,
                       env={"MEMGATE_FAKE_DET_PCT": str(det), "MEMGATE_FAKE_RSS_PCT": str(rss)})

    def test_mutation_proof_deterministic(self):
        self.assertEqual(self.verdict(0, 0)[0], 0)
        self.assertEqual(self.verdict(1, 0)[0], 0)           # +1 % passes
        rc, out, _ = self.verdict(5, 0)                      # +5 % fails
        self.assertEqual(rc, 1)
        self.assertIn("MEMGATE FAIL b1_hello_O1: arenas_bytes", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith("MEMGATE FAIL"))

    def test_mutation_proof_rss(self):
        self.assertEqual(self.verdict(0, 10)[0], 0)          # +10 % passes
        rc, out, _ = self.verdict(0, 20)                     # +20 % fails
        self.assertEqual(rc, 1)
        self.assertIn("rss_mb", out)

    def test_pass_line_and_table(self):
        rc, out, _ = self.verdict()
        self.assertEqual(rc, 0)
        self.assertIn("| b1_hello_O1 |", out)
        self.assertTrue(out.strip().splitlines()[-1].startswith("MEMGATE PASS (2 workload(s))"))

    def test_cap_of_active_milestone(self):
        rc, out, _ = self.verdict(0, 0, "--milestone", "M2")
        self.assertEqual(rc, 1)
        self.assertIn("above the active milestone cap 128.0", out)
        self.assertEqual(self.verdict(0, 0, "--milestone", "M1")[0], 1)    # 400 MB > 256

    def test_json_out(self):
        jo = self.tmp / "o.json"
        rc, _, _ = self.verdict(5, 0, "--json-out", str(jo))
        doc = json.loads(jo.read_text(encoding="utf-8"))
        self.assertEqual(doc["exit"], 1)
        self.assertEqual({r["id"]: r["status"] for r in doc["rows"]}, {"b1_hello_O1": "FAIL", "b3_x": "FAIL"})

    def test_missing_baseline_is_an_environment_error(self):
        self.baseline.unlink()
        rc, _, err = self.verdict()
        self.assertEqual(rc, 2)
        self.assertIn("baseline", err)

    def test_full_corpus_needs_a_build_log(self):
        rc, _, err = self.go("--corpus", "full", "--compiler", str(self.stub), "--runs", "1")
        self.assertEqual(rc, 2)
        self.assertIn("--build-log", err)

    def test_update_baseline_refused_in_fake_mode(self):
        self.assertEqual(self.verdict(0, 0, "--update-baseline")[0], 2)


class StubCompiler(Fixture):
    GOOD = {"b1_hello_O1": {"arenas": 1000000, "rss": 100.0}, "b3_x": {"arenas": 2000000, "rss": 400.0, "heap": 500000}}

    def test_passes_at_baseline(self):
        self.stub_cfg_write(**self.GOOD)
        rc, out, err = self.go("--corpus", "small")
        self.assertEqual(rc, 0, out + err)

    def test_regression_fails_and_names_the_workload(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["b3_x"]["arenas"] = 2100000
        self.stub_cfg_write(**cfg)
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("MEMGATE FAIL b3_x: arenas_bytes 2100000", out)

    def test_rss_is_the_minimum_of_the_runs(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["b1_hello_O1"]["rss"] = 112.0          # run 1: 112, run 2: 115 -> min 112 < 115
        self.stub_cfg_write(**cfg)
        self.assertEqual(self.go("--corpus", "small")[0], 0)

    def test_nondeterministic_arenas_fail(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["jitter"] = 5000                        # 0.5 % between two runs
        self.stub_cfg_write(**cfg)
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("NONDETERMINISTIC arenas_bytes", out)

    def test_tiny_run_to_run_jitter_is_absorbed_with_the_maximum(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["jitter"] = 13                          # a few bytes: observed in the real compiler (13 bytes of 47 MB)
        self.stub_cfg_write(**cfg)
        jo = self.tmp / "j.json"
        rc, out, err = self.go("--corpus", "small", "--json-out", str(jo))
        self.assertEqual(rc, 0, out + err)
        rows = {r["id"]: r for r in json.loads(jo.read_text(encoding="utf-8"))["rows"]}
        self.assertEqual(rows["b1_hello_O1"]["measured"]["arenas_bytes"], 1000013)

    def test_compile_failure_and_missing_total_line_fail(self):
        self.stub_cfg_write(fail=True)
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("stub failure", out)
        self.stub_cfg_write(silent=True)
        rc, out, _ = self.go("--corpus", "small")
        self.assertEqual(rc, 1)
        self.assertIn("no `mem: total` line", out)

    def test_missing_compiler_is_an_environment_error(self):
        rc, _, err = run_main(["--root", str(self.tmp), "--corpus", "small", "--compiler", str(self.tmp / "nope.exe")])
        self.assertEqual(rc, 2)
        self.assertIn("does not exist", err)

    def test_full_corpus_with_build_log(self):
        self.stub_cfg_write(**self.GOOD)
        base = json.loads(self.baseline.read_text(encoding="utf-8"))
        base["workloads"]["b5_self"] = {"rss_mb": 5160.0}
        self.baseline.write_text(json.dumps(base), encoding="utf-8")
        log = self.tmp / "build.log"
        log.write_text(Parsing.LOG, encoding="utf-8")
        rc, out, err = self.go("--corpus", "full", "--build-log", str(log))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("| b5_self |", out)
        base["workloads"]["b5_self"] = {"rss_mb": 4000.0}          # 5160 > 4000 x 1.15
        self.baseline.write_text(json.dumps(base), encoding="utf-8")
        rc, out, _ = self.go("--corpus", "full", "--build-log", str(log))
        self.assertEqual(rc, 1)
        self.assertIn("MEMGATE FAIL b5_self: rss_mb", out)

    def test_update_baseline_ratchets_down_only(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["b3_x"]["arenas"] = 1800000            # lower: ratchets
        cfg["b1_hello_O1"]["arenas"] = 1015000     # +1.5 %: within tolerance, stays
        self.stub_cfg_write(**cfg)
        rc, out, err = self.go("--corpus", "small", "--update-baseline")
        self.assertEqual(rc, 0, out + err)
        w = json.loads(self.baseline.read_text(encoding="utf-8"))["workloads"]
        self.assertEqual(w["b3_x"]["arenas_bytes"], 1800000)
        self.assertEqual(w["b1_hello_O1"]["arenas_bytes"], 1000000)
        self.assertEqual(w["b3_x"]["heap_peak_bytes"], 500000)
        meta = json.loads(self.baseline.read_text(encoding="utf-8"))["recorded"]
        self.assertIn("date", meta)

    def test_update_baseline_cannot_hide_a_regression(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["b1_hello_O1"]["arenas"] = 1100000     # +10 %
        self.stub_cfg_write(**cfg)
        rc, out, _ = self.go("--corpus", "small", "--update-baseline")
        self.assertEqual(rc, 1)
        w = json.loads(self.baseline.read_text(encoding="utf-8"))["workloads"]
        self.assertEqual(w["b1_hello_O1"]["arenas_bytes"], 1000000)

    def test_update_baseline_allow_raise(self):
        cfg = json.loads(json.dumps(self.GOOD))
        cfg["b1_hello_O1"]["arenas"] = 1100000
        self.stub_cfg_write(**cfg)
        rc, out, err = self.go("--corpus", "small", "--update-baseline", "--allow-raise", "ADR-0064")
        self.assertEqual(rc, 0, out + err)
        doc = json.loads(self.baseline.read_text(encoding="utf-8"))
        self.assertEqual(doc["workloads"]["b1_hello_O1"]["arenas_bytes"], 1100000)
        self.assertEqual(doc["raised"][0]["adr"], "ADR-0064")
        rc, _, err = self.go("--corpus", "small", "--update-baseline", "--allow-raise", "ADR-4242")
        self.assertEqual(rc, 2)

    def test_first_recording_creates_the_baseline(self):
        self.baseline.unlink()
        self.stub_cfg_write(**self.GOOD)
        rc, out, err = self.go("--corpus", "small", "--update-baseline")
        self.assertEqual(rc, 0, out + err)
        w = json.loads(self.baseline.read_text(encoding="utf-8"))["workloads"]
        self.assertEqual(w["b3_x"]["heap_peak_bytes"], 500000)
        self.assertEqual(w["b1_hello_O1"]["arenas_bytes"], 1000000)



class PlatformBaseline(unittest.TestCase):
    """T651r: per-platform baseline/caps; first recording is not a raise, then the ratchet applies."""

    def test_baseline_workloads_platform_overrides_shared(self):
        base = {"workloads": BASE, "platforms": {"linux-x86_64": {"workloads": {"b1_hello_O1": {"rss_mb": 6.6}}}}}
        w = memgate.baseline_workloads(base, "linux-x86_64")
        self.assertEqual(w["b1_hello_O1"], {"arenas_bytes": 1000000, "rss_mb": 6.6})
        self.assertEqual(memgate.baseline_workloads(base, "windows-x86_64")["b1_hello_O1"]["rss_mb"], 100.0)
        self.assertEqual(BASE["b1_hello_O1"]["rss_mb"], 100.0)     # input not mutated

    def test_first_linux_recording_above_windows_number_is_not_a_raise(self):
        m = {"b1_hello_O1": {"arenas_bytes": 1040000, "rss_mb": 6.6}}
        new, ch = memgate.update_baseline({"workloads": BASE}, m, None, plat="linux-x86_64")
        self.assertEqual(new["platforms"]["linux-x86_64"]["workloads"]["b1_hello_O1"]["arenas_bytes"], 1040000)
        self.assertEqual(new["workloads"]["b1_hello_O1"]["arenas_bytes"], 1000000)   # Windows untouched
        self.assertNotIn("raised", new)
        self.assertTrue(all(c[4].startswith("recorded") for c in ch))

    def test_linux_ratchet_refuses_growth_without_adr(self):
        base = {"workloads": BASE,
                "platforms": {"linux-x86_64": {"workloads": {"b1_hello_O1": {"arenas_bytes": 1040000, "rss_mb": 6.6}}}}}
        m = {"b1_hello_O1": {"arenas_bytes": 1100000, "rss_mb": 6.6}}
        new, ch = memgate.update_baseline(base, m, None, plat="linux-x86_64")
        self.assertEqual(new["platforms"]["linux-x86_64"]["workloads"]["b1_hello_O1"]["arenas_bytes"], 1040000)
        self.assertEqual(ch, [])
        new, ch = memgate.update_baseline(base, m, "ADR-0064", lambda adr: True, plat="linux-x86_64")
        self.assertEqual(new["platforms"]["linux-x86_64"]["workloads"]["b1_hello_O1"]["arenas_bytes"], 1100000)
        self.assertEqual(new["raised"][0]["platform"], "linux-x86_64")
        with self.assertRaises(memgate.MemgateError):
            memgate.update_baseline(base, m, "ADR-4242", lambda adr: False, plat="linux-x86_64")

    def test_platform_caps_override_and_shipped_linux_caps_equal_windows(self):
        caps = dict(CAPS, platforms={"linux-x86_64": {"milestones": {"M2": {"b3_x": {"rss_mb": 999}}}}})
        _ms, m = memgate.active_caps(caps, "M2", "linux-x86_64")
        self.assertEqual(m["b3_x"], {"rss_mb": 999})
        _ms, m = memgate.active_caps(caps, "M2", "windows-x86_64")
        self.assertEqual(m["b3_x"], {"rss_mb": 128})
        shipped = json.loads((TOOLS.parent / "tests/perf/memory/caps.json").read_text(encoding="utf-8"))
        self.assertEqual(shipped["platforms"]["linux-x86_64"]["milestones"]["M2"], shipped["milestones"]["M2"])
        base = json.loads((TOOLS.parent / "tests/perf/memory/baseline.json").read_text(encoding="utf-8"))
        linux = base["platforms"]["linux-x86_64"]["workloads"]
        self.assertEqual(sorted(linux), ["b1_hello_O0", "b1_hello_O1", "b2_json_fmt_O1",
                                         "b3_intrinsic_ops_O1", "b4_gen_large_O1"])
        for wid, vals in linux.items():     # recorded Linux RSS passes the unchanged milestone caps
            self.assertLessEqual(vals["rss_mb"], shipped["milestones"]["M2"][wid]["rss_mb"], wid)

if __name__ == "__main__":
    unittest.main()
