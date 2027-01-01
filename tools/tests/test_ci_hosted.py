#!/usr/bin/env python3
"""Self-tests of tools/ci_hosted.py (T499f): `python tools/tests/test_ci_hosted.py [-v]`.

Fake test trees are built in a temporary directory so that every exclusion rule and every --check problem has a
case of its own; two tests run the tool on the real repository list. Python 3 standard library only.
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
REPO = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import ci_hosted  # noqa: E402

RUN_OK = "// test: run\nfn main() {\n}\n"
UI_ERR = "// test: ui\nfn main() {\n    let x; //~ ERROR AX_TYPE_UNKNOWN\n}\n"
DIFF_OK = "// test: diff\n// input: ../run/basic/a.ax\ncmd: {compiler} version\nexit: 0\n"
SMOKE = ("always: run/basic/a.ax\nalways: ui/e.ax\nalways: diff/d.ax\n"
         "pool run: run/basic/a.ax\npool ui: ui/e.ax\npool diff: diff/d.ax\n"
         "pool selfhost: selfhost/light/l.ax\npool perf: perf/p.ax\n")


class FakeRepo(object):
    """A throw-away repository root with tests/, tests/smoke.list and a baseline file."""

    def __init__(self, files, baseline=()):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        base = {"tests/smoke.list": SMOKE, "tests/run/basic/a.ax": RUN_OK, "tests/ui/e.ax": UI_ERR,
                "tests/diff/d.ax": DIFF_OK, "tests/selfhost/light/l.ax": RUN_OK, "tests/perf/p.ax": RUN_OK}
        base.update(files)
        for rel, text in base.items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode("utf-8"))
        (self.root / "_workspaces").mkdir()
        (self.root / "_workspaces" / "baseline-failures.txt").write_text(
            "# comment\n" + "".join("%s class:tag T000\n" % b for b in baseline))

    def select(self, list_text, durations=None, bound_min=60.0, jobs=2, heavy_s=120.0, platform="windows"):
        import axtest
        import axtest_affected
        tests = axtest.discover(self.root / "tests")
        cl = ci_hosted.parse_list(list_text)
        baseline = ci_hosted.read_ids_file(self.root / "_workspaces" / "baseline-failures.txt")
        return ci_hosted.select_ids(self.root, tests, durations or {}, cl, baseline, heavy_s, jobs, bound_min,
                                    axtest_affected, platform=platform)

    def test(self, tid):
        import axtest
        return {t.id: t for t in axtest.discover(self.root / "tests")}[tid]

    def close(self):
        self.tmp.cleanup()


ALWAYS = "always: run/basic/a.ax\nalways: ui/e.ax\nalways: diff/d.ax\n"


class ParseTests(unittest.TestCase):
    def test_all_line_kinds(self):
        cl = ci_hosted.parse_list("# c\n\nalways: a.ax\nid: b.ax\ngroup: run/basic/\nsmoke-seed: 7\nexclude: c.ax\n")
        self.assertEqual([i for _l, i in cl.excludes], ["c.ax"])
        self.assertEqual([i for _l, i in cl.always], ["a.ax"])
        self.assertEqual([i for _l, i in cl.ids], ["b.ax"])
        self.assertEqual([g for _l, g in cl.groups], ["run/basic"])
        self.assertEqual(cl.smoke_seed[1], 7)

    def test_malformed_lines_are_reported_together(self):
        with self.assertRaises(ci_hosted.ListError) as cm:
            ci_hosted.parse_list("pool x: y\ngroup: ../etc\nsmoke-seed: -1\n")
        msg = str(cm.exception)
        self.assertIn("line 1", msg)
        self.assertIn("line 2", msg)
        self.assertIn("line 3", msg)

    def test_group_with_tests_prefix_is_refused(self):
        with self.assertRaises(ci_hosted.ListError):
            ci_hosted.parse_list("group: tests/run\n")

    def test_smoke_seed_twice(self):
        with self.assertRaises(ci_hosted.ListError):
            ci_hosted.parse_list("smoke-seed: 0\nsmoke-seed: 1\n")


class ExclusionTests(unittest.TestCase):
    def check(self, rel, text, extra=None, baseline=(), excludes=(), smoke=("selfhost/light/l.ax",),
              platform="windows", explicit=False):
        files = {rel: text}
        files.update(extra or {})
        fr = FakeRepo(files)
        self.addCleanup(fr.close)
        tid = rel[len("tests/"):]
        return ci_hosted.exclusion(fr.test(tid), set(baseline), set(smoke), set(excludes),
                                   platform=platform, explicit=explicit)

    def test_perf_is_excluded(self):
        self.assertEqual(self.check("tests/perf/q.ax", RUN_OK), "perf/**")

    def test_baseline_id_is_excluded(self):
        self.assertEqual(self.check("tests/run/b.ax", RUN_OK, baseline=("run/b.ax",)), "baseline-failure")

    def test_heavy_selfhost_vs_smoke_pool_selfhost(self):
        self.assertEqual(self.check("tests/selfhost/big/b.ax", RUN_OK), "heavy-selfhost")
        self.assertIsNone(self.check("tests/selfhost/light/l.ax", RUN_OK))

    def test_listed_exclude(self):
        self.assertEqual(self.check("tests/run/slow.ax", RUN_OK, excludes=("run/slow.ax",)), "listed-exclude")
        self.assertIsNone(self.check("tests/run/ok.ax", RUN_OK, excludes=("run/slow.ax",)))

    def test_axiom0_internal(self):
        self.assertEqual(self.check("tests/run/i.ax", "// test: run\n// requires: axiom0-internal\nfn main() {\n}\n"),
                         "requires axiom0-internal")

    def test_skip_unless_tool(self):
        why = self.check("tests/link/t.test", "skip-unless: tool ld\ncmd: {compiler} version\nexit: 0\n")
        self.assertEqual(why, "host tool ld")

    def test_cmd_script_mentioning_gnu_tool(self):
        files = {"tests/link/o.py": "import subprocess\nsubprocess.run(['objdump', '-d', 'x'])\n"}
        why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n", extra=files)
        self.assertTrue(why.startswith("host tool"), why)

    def test_cmd_script_with_ld_command_and_wsl_and_qemu(self):
        for body in ("import shutil\nshutil.which('ld')\n", "run(['wsl.exe', 'ls'])\n", "run(['qemu-x86_64', 'a'])\n"):
            files = {"tests/link/o.py": body}
            why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n", extra=files)
            self.assertTrue(why and why.startswith("host tool"), body)

    def test_comment_and_prose_do_not_exclude(self):
        files = {"tests/link/o.py": "# no gcc, no objdump, no ld here\nprint('hold the old field')\n"}
        why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n", extra=files)
        self.assertIsNone(why)

    def test_linux_explicit_id_may_use_runner_tools(self):
        for body in ("run(['gcc', '-shared', 'x.c'])\n", "run(['readelf', '-d', 'x'])\n",
                     "run(['clang', '--target=aarch64-linux-gnu', '-c', 't.s'])\n",
                     "import shutil\nshutil.which('ld')\n"):
            files = {"tests/link/o.py": body}
            why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n",
                             extra=files, platform="linux", explicit=True)
            self.assertIsNone(why, body)

    def test_linux_group_expansion_still_excludes_runner_tools(self):
        files = {"tests/link/o.py": "run(['objdump', '-d', 'x'])\n"}
        why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n",
                         extra=files, platform="linux", explicit=False)
        self.assertTrue(why.startswith("host tool"), why)

    def test_windows_explicit_id_still_excludes_runner_tools(self):
        files = {"tests/link/o.py": "run(['gcc', '-shared', 'x.c'])\n"}
        why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n",
                         extra=files, platform="windows", explicit=True)
        self.assertTrue(why.startswith("host tool"), why)

    def test_linux_explicit_id_unguarded_wsl_qemu_mingw_excluded(self):
        for body, tool in (("run(['wsl.exe', 'ls'])\n", "wsl"), ("run(['qemu-aarch64', 'a'])\n", "qemu"),
                           ("run(['x86_64-w64-mingw32-gcc', 'x.c'])\n", "mingw"),
                           ("run(['objdump.exe', '-d', 'x'])\n", "objdump.exe")):
            files = {"tests/link/o.py": body}
            why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n",
                             extra=files, platform="linux", explicit=True)
            self.assertTrue(why and tool in why, (body, why))

    def test_linux_explicit_id_guarded_optional_leg_is_kept(self):
        body = ("import shutil\nqemu = shutil.which('qemu-aarch64')\n"
                "print('NOT-CHECKED qemu-aarch64') if qemu is None else run([qemu, 'a'])\n")
        files = {"tests/link/o.py": body}
        why = self.check("tests/link/o.test", "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n",
                         extra=files, platform="linux", explicit=True)
        self.assertIsNone(why)

    def test_linux_explicit_skip_unless_runner_tool(self):
        why = self.check("tests/link/t.test", "skip-unless: tool gcc\ncmd: {compiler} version\nexit: 0\n",
                         platform="linux", explicit=True)
        self.assertIsNone(why)
        why = self.check("tests/link/t.test", "skip-unless: tool wsl\ncmd: {compiler} version\nexit: 0\n",
                         platform="linux", explicit=True)
        self.assertEqual(why, "host tool wsl")

    def test_plain_run_test_is_kept(self):
        self.assertIsNone(self.check("tests/run/k.ax", RUN_OK))


class SelectionTests(unittest.TestCase):
    def test_groups_smoke_draw_and_postconditions(self):
        fr = FakeRepo({"tests/run/basic/b.ax": RUN_OK, "tests/run/basic/bad.ax": RUN_OK,
                       "tests/run/basic/x.test": "skip-unless: tool gcc\ncmd: {compiler} version\nexit: 0\n"},
                      baseline=("run/basic/bad.ax",))
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "group: run/basic\nsmoke-seed: 0\nid: selfhost/light/l.ax\n")
        self.assertEqual(sel.problems, [])
        self.assertIn("run/basic/b.ax", sel.ids)
        self.assertNotIn("run/basic/bad.ax", sel.ids)
        self.assertNotIn("run/basic/x.test", sel.ids)
        self.assertNotIn("perf/p.ax", sel.ids)               # the smoke pool entry of perf is dropped
        self.assertIn("selfhost/light/l.ax", sel.ids)
        self.assertEqual(sel.excluded.get("baseline-failure"), 1)
        self.assertEqual(sel.excluded.get("host tool gcc"), 1)
        self.assertEqual(sel.ids, sorted(set(sel.ids)))

    def test_linux_explicit_host_tool_id_selected_group_id_dropped(self):
        fr = FakeRepo({"tests/link/o.py": "run(['readelf', '-d', 'x'])\n",
                       "tests/link/o.test": "cmd: python {test_dir}/o.py {compiler}\nexit: 0\n",
                       "tests/link/p.py": "run(['objdump', '-d', 'x'])\n",
                       "tests/link/p.test": "cmd: python {test_dir}/p.py {compiler}\nexit: 0\n",
                       "tests/link/plain.ax": RUN_OK})
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "id: link/o.test\ngroup: link\n", platform="linux")
        self.assertEqual(sel.problems, [])
        self.assertIn("link/o.test", sel.ids)
        self.assertNotIn("link/p.test", sel.ids)

    def test_selection_is_deterministic(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        text = ALWAYS + "smoke-seed: 3\ngroup: run\n"
        self.assertEqual(fr.select(text).ids, fr.select(text).ids)

    def test_explicit_excluded_id_is_a_problem(self):
        fr = FakeRepo({}, baseline=("run/basic/a.ax",))
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "id: perf/p.ax\n")
        joined = "\n".join(sel.problems)
        self.assertIn("always run/basic/a.ax is excluded by rule `baseline-failure`", joined)
        self.assertIn("id perf/p.ax is excluded by rule `perf/**`", joined)

    def test_unknown_id_and_empty_group(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "id: nope/x.ax\ngroup: no/such\n")
        joined = "\n".join(sel.problems)
        self.assertIn("unknown test id nope/x.ax", joined)
        self.assertIn("group no/such matches no test", joined)

    def test_every_smoke_always_id_must_be_listed(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        sel = fr.select("always: run/basic/a.ax\nalways: ui/e.ax\n")
        self.assertTrue(any("missing `always: diff/d.ax`" in p for p in sel.problems), sel.problems)

    def test_group_boundary_is_a_directory(self):
        fr = FakeRepo({"tests/run/basic2/z.ax": RUN_OK})
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "group: run/basic\n")
        self.assertNotIn("run/basic2/z.ax", sel.ids)

    def test_group_whose_every_id_is_excluded_is_a_problem(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "group: perf\n")
        self.assertTrue(any("every id of group perf is excluded" in p for p in sel.problems), sel.problems)

    def test_predicted_time_bound(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        dur = {"run/basic/a.ax": {"interp": 50000, "native": 50000}, "ui/e.ax": {"-": 100000},
               "diff/d.ax": {"-": 100000}}                      # 300 s total, 150 s at -j 2
        ok = fr.select(ALWAYS, durations=dur, bound_min=3.0)
        self.assertEqual(ok.problems, [])
        self.assertAlmostEqual(ok.est_s, 150.0)
        bad = fr.select(ALWAYS, durations=dur, bound_min=2.0)
        self.assertTrue(any("exceeds the 2 min bound" in p for p in bad.problems), bad.problems)

    def test_recorded_heavy_id_needs_an_exclude_line(self):
        fr = FakeRepo({"tests/run/basic/slow.ax": RUN_OK})
        self.addCleanup(fr.close)
        dur = {"run/basic/slow.ax": {"interp": 60000, "native": 70000}}      # 130 s > 120 s
        bad = fr.select(ALWAYS + "group: run/basic\n", durations=dur)
        self.assertTrue(any("add `exclude: run/basic/slow.ax`" in p for p in bad.problems), bad.problems)
        text = ALWAYS + "group: run/basic\nexclude: run/basic/slow.ax\n"
        ok = fr.select(text, durations=dur)
        self.assertEqual(ok.problems, [])
        self.assertNotIn("run/basic/slow.ax", ok.ids)
        self.assertEqual(ok.excluded.get("listed-exclude"), 1)
        # the selection is the same without durations (fresh checkout)
        self.assertEqual(fr.select(text).ids, ok.ids)

    def test_exclude_of_unknown_id_is_a_problem(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS + "exclude: nope/x.ax\n")
        self.assertTrue(any("exclude of unknown test id nope/x.ax" in p for p in sel.problems), sel.problems)

    def test_missing_durations_is_unverified_not_failed(self):
        fr = FakeRepo({})
        self.addCleanup(fr.close)
        sel = fr.select(ALWAYS, durations={})
        self.assertEqual(sel.problems, [])
        self.assertTrue(any("UNVERIFIED" in n for n in sel.notes), sel.notes)


class RealRepoTests(unittest.TestCase):
    def run_main(self, args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ci_hosted.main(args)
        return rc, buf.getvalue()

    def test_committed_list_checks_clean(self):
        rc, out = self.run_main(["--check", "--root", str(REPO)])
        self.assertEqual(rc, 0, out)
        self.assertIn("CI-HOSTED CHECK OK", out)

    def test_committed_linux_list_checks_clean_and_names_dynamic_suites(self):
        rc, out = self.run_main(["--check", "--root", str(REPO),
                                 "--list-file", str(REPO / "tests" / "ci-hosted-linux.list")])
        self.assertEqual(rc, 0, out)
        self.assertIn("CI-HOSTED CHECK OK", out)
        rc, out = self.run_main(["--dry-run", "--root", str(REPO),
                                 "--list-file", str(REPO / "tests" / "ci-hosted-linux.list")])
        self.assertEqual(rc, 0, out)
        ids = [l for l in out.splitlines() if l and not l.startswith("CI-HOSTED")]
        for must in ("conformance/p16/e16_2_linux_elf_dyn/binding_policy.test",
                     "conformance/p16/e16_2_linux_elf_dyn/libc_interop.test",
                     "conformance/p16/e16_2_linux_elf_dyn/pie_structure.test",
                     "conformance/p16/e16_2_linux_elf_dyn/shared_object.test",
                     "conformance/p16/e16_3_aarch64_linux/e16_3_conformance.test",
                     "run/linux_dyn/linux_dyn.test",
                     "encode/aarch64/a64_as_diff.test"):
            self.assertIn(must, ids)

    def test_dry_run_lists_no_perf_and_no_baseline_id(self):
        rc, out = self.run_main(["--dry-run", "--root", str(REPO)])
        self.assertEqual(rc, 0, out)
        ids = [l for l in out.splitlines() if l and not l.startswith("CI-HOSTED")]
        self.assertGreater(len(ids), 100)
        baseline = ci_hosted.read_ids_file(REPO / "_workspaces" / "baseline-failures.txt")
        self.assertFalse([i for i in ids if i.startswith("perf/")])
        self.assertFalse([i for i in ids if i in baseline])
        self.assertFalse([i for i in ids if i.startswith("selfhost/") and "/" in i
                          and i not in ci_hosted_smoke_ids()])
        for must in ("run/str/hello.ax", "ui/typeck/type_unknown.ax", "diff/002-arithmetic.ax"):
            self.assertIn(must, ids)

    def test_every_smoke_always_id_is_in_the_list(self):
        import axtest_affected
        text = (REPO / "tests" / "ci-hosted.list").read_text(encoding="utf-8")
        cl = ci_hosted.parse_list(text)
        listed = {i for _l, i in cl.always}
        for a in axtest_affected.read_smoke(REPO).always:
            self.assertIn(a, listed)

    def test_run_refuses_without_compiler(self):
        buf = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = ci_hosted.main(["--root", str(REPO)])
        self.assertEqual(rc, 2)
        self.assertIn("--compiler is required", err.getvalue())


class Annotations(unittest.TestCase):
    def test_failed_tests_are_named(self):
        text = "FAIL    run/a.ax [native]: exit 1, 50% off\r\nTIMEOUT ui/b.ax\nSKIP    x\nTOTAL 3 PASS 1 FAIL 2\n"
        self.assertEqual(ci_hosted.failure_annotations(text),
                         ["::error::FAIL    run/a.ax [native]: exit 1, 50%25 off", "::error::TIMEOUT ui/b.ax"])

    def test_the_rest_is_counted(self):
        out = ci_hosted.failure_annotations("".join("FAIL    t%d\n" % i for i in range(12)))
        self.assertEqual((len(out), out[-1]), (10, "::error::and 3 more failed tests"))


def ci_hosted_smoke_ids():
    import axtest_affected
    return set(axtest_affected.all_smoke_ids(REPO))


if __name__ == "__main__":
    verbose = "-v" in sys.argv
    suite = unittest.TestLoader().loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2 if verbose else 1).run(suite)
    print("SELFTEST %d tests, %d failures, %d errors" % (result.testsRun, len(result.failures), len(result.errors)))
    sys.exit(0 if result.wasSuccessful() else 1)
