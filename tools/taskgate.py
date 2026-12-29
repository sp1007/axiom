#!/usr/bin/env python3
"""taskgate - the whole per-task QA gate scope in one command (T437a; `.claude/agents/axiom-qa.md`
"Per-task gate scope"; ADR-0041 §4/§6). Not the phase-gate checker (that is tools/gatecheck.py).

    python tools/taskgate.py --task <ID> [--range <base>..<head> | --changed @file] [--compiler PATH] [-j 2]
                             [--no-cache] [--seed N] [--json-out PATH] [--extra <id> ...]
                             [--baseline FILE] [--cache-dir DIR] [--root DIR]

Runs, deduplicated and in one `axtest.py` invocation with `--gate --baseline <file>`:
  (1) own       the task's own tests: every test under a `tests/...` entry of the task's `paths:` + `--extra`;
  (2) affected  `axtest.py --affected` of the change set (derivation printed), plus the tool self-test
                directories it selects (`tools/tests/X/run_selftests.py`, run separately);
  (3) smoke     `axtest.py --smoke` (tests/smoke.list; seed printed);
  (4) archcheck `tools/archcheck.py`;
  (5) smoke-check `axtest.py --smoke --check` (tests/smoke.list hygiene; printed, fails the gate only when the
      change set adds a top-level `tests/<group>/` that has no pool entry);
  (6) memgate   `tools/memgate.py --corpus small` (T781; ADR-0064 D6) when the change set touches `compiler/` or
      `std/`: memory baseline and ratchet of the B1-B4 corpus; a memgate failure fails the gate. Skipped (and said so)
      when the change set touches neither or the repository has no `tests/perf/memory/baseline.json`.
The compiler under test is `--compiler` when given; otherwise `build/axiomc2` of the root (`build/axiomc2.exe` on
Windows), and the gate stops with exit 2 when that file does not exist (T799n: axtest's own default is the frozen
axiom0 on Windows, and a gate that tests it proves nothing). The first output line names the compiler.
The change set defaults to the working-tree changes of the root against its HEAD (inside a QA snapshot
`build-snap-<ID>` that is exactly the task's change set); `--range` or `--changed` override it.

Live progress (T473e): before the run it prints `planned: N ids (...), K under selfhost/; ETA <= Xm at -j J` to
stderr (the ETA is an upper bound from the axtest duration store; `unknown` without history), streams axtest's
`--progress` lines `[k/N] STATE id (secs)` as tests complete and a `still running: <ids>` heartbeat after 300 s
without a completion. stdout (the Markdown block) and the JSON are unchanged apart from a `planned` entry.

Prints a Markdown block for the QA file (counts per part and per group, affected-set derivation,
CACHED/miss/sample counts and seed, WEAK-NATIVE, NEW/BASELINE failures, tool self-tests, archcheck, wall time)
and writes the same as JSON with `--json-out`.

Exit status: 0 only if archcheck is clean, memgate (when it applies) passes, no newly added test group lacks a smoke pool, no failing id lies outside the baseline (tool self-test failures
count as new failures) and no WEAK-NATIVE test is among the task's own or changed tests; otherwise 1;
2 for a usage/environment error. Python 3 standard library only.
"""

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import axtest  # noqa: E402
import axtest_affected  # noqa: E402
import axtest_cache  # noqa: E402
import hostenv  # noqa: E402

FAIL_STATES = ("FAIL", "XPASS", "CRASH", "TIMEOUT")


def platform_key():
    """The gate platform of this host (T651r): `windows-x86_64` or `linux-x86_64` (else the host triple)."""
    if hostenv.WINDOWS:
        return "windows-x86_64"
    return "linux-x86_64" if hostenv.HOST_TRIPLE.endswith("linux-gnu") else hostenv.HOST_TRIPLE


def windows_only_excluded(root, ids, windows=None):
    """Ids the gate must not select on a non-Windows host (T651r): whole-id patterns of
    `tests/windows-only.list`. Mode patterns (`<id> [native]`) do not exclude the id: its other modes
    (interp) still run and axtest reports the listed modes as SKIP. On Windows nothing is excluded."""
    if hostenv.WINDOWS if windows is None else windows:
        return []
    listed = Path(root) / "tests" / "windows-only.list"
    if not listed.is_file():
        return []
    patterns = [pat for pat, _reason in axtest.read_windows_only(str(listed)) if " [" not in pat]
    return sorted(i for i in ids if any(fnmatch.fnmatchcase(i, pat) for pat in patterns))


def platform_exclude_requires(given, windows=None):
    """`--exclude-requires` values for this host (T651r): off Windows there is no axiom0 (ADR-0068), so
    `axiom0-internal` tests (C-driver binaries of the axiom0 CMake build) are excluded by default, as the
    QA gate command already does by hand on Windows. Returns (values, added-by-default)."""
    values = list(given or [])
    added = []
    if not (hostenv.WINDOWS if windows is None else windows) and "axiom0-internal" not in values:
        values.append("axiom0-internal")
        added.append("axiom0-internal")
    return values, added
DERIVATION_LINES_MAX = 400


class GateError(Exception):
    pass


def find_task_file(root, tid):
    for base in (Path(root), axtest_cache.main_checkout(root)):
        tasks = base / "_workspaces" / "tasks"
        for sub in ("doing", "todo", "done", "blocked"):
            d = tasks / sub
            if d.is_dir():
                for p in sorted(d.glob("%s-*.md" % tid)):
                    return p
                p = d / ("%s.md" % tid)
                if p.is_file():
                    return p
    return None


def task_paths(task_file):
    text = task_file.read_bytes().decode("utf-8", "replace")
    m = re.search(r"^paths:\s*\[(.*?)\]\s*$", text, re.M)
    if not m:
        return []
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()]


def own_test_ids(paths, tests):
    ids = set()
    for p in paths:
        p = p.rstrip("/")
        if not p.startswith("tests/"):
            continue
        rel = p[len("tests/"):]
        for t in tests:
            if t.id == rel or t.id.startswith(rel + "/"):
                ids.add(t.id)
    return ids


def run_cmd(cmd, cwd, timeout=None):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, b"", b"timeout", time.time() - t0
    return p.returncode, p.stdout, p.stderr, time.time() - t0


def run_streaming(cmd, cwd, echo):
    """Like run_cmd without a timeout, but every stderr line of the child is passed to `echo(text)` as soon as it
    arrives (T473e). Returns the same (rc, stdout bytes, stderr bytes, seconds); stdout is read on a thread."""
    import threading
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out_parts = []
    reader = threading.Thread(target=lambda: out_parts.append(p.stdout.read()), daemon=True)
    reader.start()
    err_parts = []
    for raw in iter(p.stderr.readline, b""):
        err_parts.append(raw)
        echo(raw.decode("utf-8", "replace").rstrip("\r\n"))
    p.wait()
    reader.join()
    return p.returncode, b"".join(out_parts), b"".join(err_parts), time.time() - t0


def fmt_duration(secs):
    secs = int(round(secs))
    if secs >= 3600:
        return "%dh%02dm" % (secs // 3600, (secs % 3600) // 60)
    if secs >= 60:
        return "%dm%02ds" % (secs // 60, secs % 60)
    return "%ds" % secs


def planned_set(parts, all_ids, durations, jobs):
    """The planned set of the gate (T473e): counts per part, selfhost ids and an ETA from the axtest duration
    store (`durations`: id -> {mode: ms}). The ETA is an upper bound: max(sum/jobs, longest id) over the ids with
    history; cached hits finish faster. `eta_s` is None (printed `unknown`) when no id has history."""
    known = []
    for i in all_ids:
        d = durations.get(i) or {}
        if d:
            known.append(sum(int(v) for v in d.values()) / 1000.0)
    eta = max(sum(known) / max(1, jobs), max(known)) if known else None
    selfhost = sum(1 for i in all_ids if i.startswith("selfhost/"))
    line = "planned: %d ids (own %d, affected %d, smoke %d; deduplicated), %d under selfhost/; ETA %s at -j %d" % (
        len(all_ids), len(parts["own"]), len(parts["affected"]), len(parts["smoke"]), selfhost,
        ("<= %s" % fmt_duration(eta)) if eta is not None else "unknown", jobs)
    if eta is not None and len(known) < len(all_ids):
        line += " (history for %d of %d ids)" % (len(known), len(all_ids))
    return {"line": line, "ids": len(all_ids), "own": len(parts["own"]), "affected": len(parts["affected"]),
            "smoke": len(parts["smoke"]), "selfhost": selfhost, "history": len(known),
            "eta_s": None if eta is None else round(eta, 1)}


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="taskgate.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--task", required=True, metavar="ID")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--range", metavar="BASE..HEAD", help="change set = git diff BASE HEAD")
    g.add_argument("--changed", metavar="@FILE", help="change set = paths listed in FILE (one per line)")
    ap.add_argument("--compiler", default=None, help="compiler under test (default: <root>/build/axiomc2[.exe]; refused when missing)")
    ap.add_argument("-j", "--jobs", type=int, default=None, metavar="N",
                    help="upper bound of tests in flight (default min(cpus, 8, floor(0.7 x available RAM / 1 GB)), "
                         "at least 1, the axtest rule; T780). axtest additionally applies its memory-token scheduler")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--seed", type=int, default=None, help="smoke seed (default: hash of the change set)")
    ap.add_argument("--json-out", metavar="PATH")
    ap.add_argument("--extra", nargs="*", default=[], metavar="ID", help="more own test ids")
    ap.add_argument("--baseline", default=None, help="default <root>/_workspaces/baseline-failures.txt")
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--root", default=str(HERE.parent))
    ap.add_argument("--timeout-scale", default=None)
    ap.add_argument("--exclude-requires", action="append", default=[])
    ap.add_argument("--build-dir", default=None, help="the {build} placeholder of exec manifests (axtest --build-dir)")
    ap.add_argument("--exe-suffix", default=None, help=argparse.SUPPRESS)   # self-test hook (stub compiler)
    ap.add_argument("--heartbeat-s", default=None, help=argparse.SUPPRESS)  # self-test hook: heartbeat interval
    ap.add_argument("--memgate-script", default=None, help=argparse.SUPPRESS)  # self-test hook: stub memgate.py
    opts = ap.parse_args(argv)
    t_start = time.time()
    root = Path(axtest.native_path(opts.root)).resolve()
    try:
        summary = gate(opts, root)
    except (GateError, axtest_affected.AffectedError) as e:
        print("taskgate: %s" % e, file=sys.stderr)
        return 2
    summary["wall_s"] = round(time.time() - t_start, 1)
    md = markdown(summary)
    print(md)
    if opts.json_out:
        Path(opts.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(opts.json_out).write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary["exit"]


def tracked_at(root, ref, group):
    """True when `tests/<group>/` has a tracked file at `ref` (None when git cannot tell)."""
    out = axtest_cache.git(root, "ls-tree", "-r", "--name-only", ref, "--", "tests/%s/" % group)
    return None if out is None else bool(out.strip())


def smoke_hygiene(root, tests, durations, changed, base_ref="HEAD", known_at_base=None):
    """`axtest.py --smoke --check` as part of the gate (T423g). Every problem of tests/smoke.list is reported;
    only a top-level test group that the change set ADDS (`tests/<g>/` has no tracked file at `base_ref`) and that
    has no pool entry fails the gate. Problems that exist independently of the change set are printed only."""
    problems, notes, est, unknown = axtest_affected.smoke_check(root, tests, durations)
    sl = axtest_affected.read_smoke(root)
    missing = [g for g in axtest_affected.test_groups(tests) if not sl.pools.get(g)]
    known_at_base = known_at_base or (lambda g: tracked_at(root, base_ref, g))
    touched = sorted({p.split("/")[1] for p in changed if p.startswith("tests/") and p.count("/") >= 2})
    new_missing = [g for g in missing if g in touched and known_at_base(g) is False]
    return {"ok": not problems, "problems": problems, "notes": notes, "estimate_s": round(est, 1),
            "unverified": bool(unknown), "new_groups_without_pool": new_missing,
            "reasons": ["new test group %s has no pool entry in tests/smoke.list (add `pool %s: <light test id>`; "
                        "see `python tools/axtest.py --smoke --check`)" % (g, g) for g in new_missing]}

MEMGATE_TRIGGERS = ("compiler/", "std/")


def memgate_applies(changed):
    """True when the change set touches `compiler/` or `std/` (T781: the memory ratchet is part of the gate)."""
    return any(p.startswith(MEMGATE_TRIGGERS) for p in changed)


def run_memgate(root, opts, changed):
    """(6) `memgate.py --corpus small` for a change set that touches compiler/ or std/ (T781). Returns the record put
    in the summary: {applies, ran, exit, markdown, reason, rows}. `ran` False with a `reason` when it does not apply
    or the repository has no memory corpus/baseline (a fixture or a pre-T781 checkout)."""
    rec = {"applies": memgate_applies(changed), "ran": False, "exit": None, "reason": "", "markdown": "", "rows": []}
    if not rec["applies"]:
        rec["reason"] = "the change set touches neither compiler/ nor std/"
        return rec
    script = Path(opts.memgate_script) if opts.memgate_script else root / "tools" / "memgate.py"
    mem = root / "tests" / "perf" / "memory"
    if not script.is_file() or not (mem / "corpus.json").is_file() or not (mem / "baseline.json").is_file():
        rec["reason"] = "no tools/memgate.py or tests/perf/memory/{corpus,baseline}.json in this root"
        return rec
    comp = Path(opts.compiler) if opts.compiler else root / hostenv.default_compiler_arg()
    if not comp.is_absolute():
        comp = root / comp
    fd, jpath = tempfile.mkstemp(prefix="taskgate-memgate-", suffix=".json")
    os.close(fd)
    try:
        rc, out, err, secs = run_cmd([sys.executable, str(script), "--corpus", "small", "--root", str(root),
                                      "--compiler", str(comp), "--json-out", jpath], root)
        rec.update({"ran": True, "exit": rc, "s": round(secs, 1)})
        text = out.decode("utf-8", "replace").strip()
        try:
            doc = json.loads(Path(jpath).read_text(encoding="utf-8"))
            rec["rows"] = [{"id": r["id"], "status": r["status"], "problems": r["problems"]} for r in doc.get("rows", [])]
            rec["milestone"] = doc.get("milestone")
        except (OSError, ValueError):
            pass
        rec["markdown"] = text if text else "\n".join(err.decode("utf-8", "replace").strip().splitlines()[-5:])
        if rc not in (0, 1):
            rec["reason"] = "memgate exited %s (environment/usage error): %s" % (rc, err.decode("utf-8", "replace").strip()[-300:])
    finally:
        try:
            os.remove(jpath)
        except OSError:
            pass
    return rec


def gate_compiler(given, root):
    """The compiler a gate tests: `given` unchanged, else the self-hosted `build/axiomc2[.exe]` of `root`. Never
    axtest's default, and never $AXIOM0 (T799n)."""
    if given:
        return given
    built = root / hostenv.default_compiler_arg()
    if not built.is_file():
        raise GateError("no compiler under test: %s does not exist. Build it (`python tools/build_axiomc.py --out "
                        "build`) or name one with --compiler" % built.as_posix())
    return built.as_posix()


def gate(opts, root):
    tf = find_task_file(root, opts.task)
    if tf is None:
        raise GateError("no task file for %s under _workspaces/tasks/" % opts.task)
    paths = task_paths(tf)
    opts.compiler = gate_compiler(opts.compiler, root)   # before the discovery, which takes minutes on a busy disk
    print("taskgate %s: compiler %s" % (opts.task, opts.compiler), file=sys.stderr, flush=True)
    tests = axtest.discover(root / "tests")
    # change set
    if opts.range:
        change_args = [opts.range]
        change_src = "range %s" % opts.range
    elif opts.changed:
        change_args = [opts.changed if opts.changed.startswith("@") else "@" + opts.changed]
        change_src = "file %s" % opts.changed.lstrip("@")
    else:
        cp = axtest_cache.changed_paths(root)
        if cp is None:
            raise GateError("%s is not a git checkout; pass --range or --changed" % root)
        fd, tmpf = tempfile.mkstemp(prefix="taskgate-changed-", suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(cp) + "\n")
        change_args = ["@" + tmpf]
        change_src = "working tree of %s vs HEAD" % root.name
    cache_dir = Path(opts.cache_dir).resolve() if opts.cache_dir else axtest_cache.default_cache_dir(root)
    # T780: the default -j follows the memory rule of axtest (an explicit -j stays an upper bound)
    avail = axtest.available_ram_bytes()
    cpus = os.cpu_count() or 1
    jobs_explicit = opts.jobs is not None
    if not jobs_explicit:
        # project rule (owner decision 2026-11-13): gates run at most -j 2 unless -j is given explicitly
        opts.jobs = min(2, axtest.default_jobs(avail, cpus))
    jobs_source = "explicit upper bound" if jobs_explicit else (
        "default min(2, cpus %d, 0.7 x %.1f GB free / 1 GB)" % (cpus, avail / axtest.GIB) if avail is not None
        else "default min(2, cpus %d); free RAM unknown" % cpus)
    try:
        aff = axtest_affected.derive(root, change_args, tests, cache_dir)
    finally:
        if change_src.startswith("working tree"):
            try:
                os.remove(change_args[0][1:])
            except OSError:
                pass
    own =own_test_ids(paths, tests) | set(opts.extra)
    unknown_extra = sorted(set(opts.extra) - {t.id for t in tests})
    seed = opts.seed if opts.seed is not None else axtest.change_seed(root, aff.changed)
    smoke = axtest_affected.smoke_select(root, tests, seed)
    parts = {"own": sorted(own), "affected": aff.ids, "smoke": smoke.ids}
    # T651r: on Linux the gate scope never selects a whole-id windows-only test, and axiom0-internal
    # tests are excluded by default (no axiom0 off Windows). Mode-specific windows-only entries stay
    # selected: axtest skips those modes and runs the rest.
    plat = platform_key()
    excluded = windows_only_excluded(root, set().union(*[set(v) for v in parts.values()]))
    if excluded:
        drop = set(excluded)
        parts = {pn: [i for i in ids if i not in drop] for pn, ids in parts.items()}
    opts.exclude_requires, exclude_added = platform_exclude_requires(opts.exclude_requires)
    all_ids = sorted(set().union(*[set(v) for v in parts.values()]))
    baseline = Path(opts.baseline) if opts.baseline else root / "_workspaces" / "baseline-failures.txt"
    if not baseline.is_file():
        raise GateError("baseline file %s does not exist" % baseline)

    # planned set + ETA (T473e), printed before anything long runs
    planned = planned_set(parts, all_ids, axtest_cache.load_durations(cache_dir), opts.jobs)
    print("taskgate %s: %s" % (opts.task, planned["line"]), file=sys.stderr, flush=True)

    # (1)-(3): one axtest run
    doc = None
    ax_lines = []
    ax_rc = 0
    ax_wall = 0.0
    if all_ids:
        fd, idf = tempfile.mkstemp(prefix="taskgate-ids-", suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(all_ids) + "\n")
        cmd = [sys.executable, str(root / "tools" / "axtest.py"), "--root", str(root), "--id-file", idf,
               "--gate", "--baseline", str(baseline), "--json", "-j", str(opts.jobs), "--progress"]
        if opts.heartbeat_s is not None:
            cmd += ["--heartbeat-s", str(opts.heartbeat_s)]
        if opts.compiler:
            cmd += ["--compiler", opts.compiler]
        if opts.no_cache:
            cmd.append("--no-cache")
        if opts.cache_dir:
            cmd += ["--cache-dir", str(cache_dir)]
        if opts.timeout_scale:
            cmd += ["--timeout-scale", opts.timeout_scale]
        if opts.build_dir:
            cmd += ["--build-dir", opts.build_dir]
        if opts.exe_suffix is not None:
            cmd += ["--exe-suffix", opts.exe_suffix]
        for r in opts.exclude_requires:
            cmd += ["--exclude-requires", r]
        ax_rc, out, err, ax_wall = run_streaming(cmd, root, lambda s: print(s, file=sys.stderr, flush=True))
        ax_lines = err.decode("utf-8", "replace").splitlines()
        try:
            doc = json.loads(out.decode("utf-8"))
        except ValueError:
            raise GateError("axtest produced no JSON document (exit %s): %s" % (ax_rc, "\n".join(ax_lines[-20:])))
        os.remove(idf)

    # (2b): tool self-tests selected by the change set. A failing self-test is "known" (does not fail the
    # gate) when its id `tools/tests/<dir>::<unittest id>` is in the baseline file or the same test fails in the
    # HEAD version of tools/ (git archive HEAD tools, run there); otherwise it is a new failure.
    baseline_ids = set(axtest.read_baseline(str(baseline)))
    tools_res = []
    for d in sorted(aff.tools):
        script = root / d / "run_selftests.py"
        if not script.is_file():
            tools_res.append({"dir": d, "state": "SKIP", "detail": "no run_selftests.py", "s": 0})
            continue
        rc, out, err, secs = run_cmd([sys.executable, str(script)], root)
        lines = (out + err).decode("utf-8", "replace").strip().splitlines()
        tail = [l for l in lines if l.startswith("SELFTEST")][-1:] or lines[-1:] or [""]
        res = {"dir": d, "state": "PASS" if rc == 0 else "FAIL", "detail": tail[0], "s": round(secs, 1),
               "failing": [], "new": [], "known": []}
        if rc != 0:
            failing = selftest_failures(d, lines)
            res["failing"] = failing
            known_base = {f for f in failing if f in baseline_ids}
            at_head = set()
            rest = [f for f in failing if f not in known_base]
            if rest:
                at_head = head_selftest_failures(root, d)
            res["known"] = sorted(known_base | (set(rest) & at_head))
            res["new"] = sorted(set(failing) - set(res["known"]))
            if failing and not res["new"]:
                res["state"] = "KNOWN"
                res["detail"] += " (every failure also fails at HEAD or is in the baseline)"
        tools_res.append(res)

    # (4) archcheck
    arch = root / "tools" / "archcheck.py"
    if arch.is_file():
        a_rc, a_out, a_err, a_secs = run_cmd([sys.executable, str(arch), "--root", str(root)], root)
        arch_lines = (a_out + a_err).decode("utf-8", "replace").strip().splitlines()
        arch_res = {"exit": a_rc, "clean": a_rc == 0, "tail": arch_lines[-5:], "s": round(a_secs, 1)}
    else:
        arch_res = {"exit": None, "clean": False, "tail": ["tools/archcheck.py missing"], "s": 0}

    # (5) smoke-list hygiene (T423g): `axtest.py --smoke --check`; fails the gate only for a newly added group
    base_ref = opts.range.split("..")[0] if opts.range and ".." in opts.range else "HEAD"
    smoke_chk = smoke_hygiene(root, tests, axtest_cache.load_durations(cache_dir), aff.changed, base_ref)

    # (6) memgate (T781): the memory ratchet, run after the test run so that it measures an otherwise idle machine
    memgate = run_memgate(root, opts, aff.changed)

    # results by id
    results = doc["results"] if doc else []
    by_id = {}
    for r in results:
        by_id.setdefault(r["id"], []).append(r)
    failing = sorted(i for i, rs in by_id.items() if any(r["state"] in FAIL_STATES for r in rs))
    failures = failure_records(results)
    base_doc = (doc or {}).get("baseline") or {"new_failures": [], "now_passing": [], "ok": True}
    new_fail = list(base_doc.get("new_failures", []))
    tool_fail = [t["dir"] for t in tools_res if t["state"] == "FAIL"]
    tool_known = sorted(f for t in tools_res for f in t.get("known", []))
    changed_tests = {i for i, rs in aff.reasons.items() if any(x.startswith("test: changed test file") for x in rs)}
    weak_scope = own | changed_tests
    weak_all = sorted({r["id"] + " [%s]" % r["mode"] for r in results if r.get("weak_native_evidence")})
    weak_task = sorted({r["id"] + " [%s]" % r["mode"] for r in results
                        if r.get("weak_native_evidence") and r["id"] in weak_scope})

    def part_counts(ids):
        c = {"ids": len(ids), "results": 0, "PASS": 0, "FAIL": 0, "SKIP": 0, "XFAIL": 0, "CACHED": 0}
        for i in ids:
            for r in by_id.get(i, []):
                c["results"] += 1
                st = r["state"]
                if st in FAIL_STATES:
                    c["FAIL"] += 1
                elif st in c:
                    c[st] += 1
                if r.get("cached"):
                    c["CACHED"] += 1
        c["skipped"] = skipped_records(by_id, ids)
        return c

    groups = {}
    for i in all_ids:
        g = i.split("/", 1)[0]
        e = groups.setdefault(g, {"ids": 0, "failing": 0, "parts": set()})
        e["ids"] += 1
        if i in failing:
            e["failing"] += 1
        for pn, ids in parts.items():
            if i in ids:
                e["parts"].add(pn)
    for e in groups.values():
        e["parts"] = sorted(e["parts"])

    reasons = []
    if not arch_res["clean"]:
        reasons.append("archcheck not clean")
    if new_fail:
        reasons.append("new failures outside the baseline: %s" % " ".join(new_fail))
    if tool_fail:
        reasons.append("tool self-tests failed: %s" % " ".join(tool_fail))
    reasons.extend(smoke_chk["reasons"])
    if memgate["ran"] and memgate["exit"] != 0:
        bad = [r["id"] for r in memgate["rows"] if r["status"] == "FAIL"]
        reasons.append("memgate %s" % (("FAIL: " + " ".join(bad)) if memgate["exit"] == 1 else "error (exit %s)" % memgate["exit"]))
    if weak_task:
        reasons.append("WEAK-NATIVE in the task's own/changed tests: %s" % " ".join(weak_task))
    if ax_rc not in (0, 1):
        reasons.append("axtest exited %s" % ax_rc)
    head = axtest_cache.git(root, "rev-parse", "HEAD")
    return {
        "schema": 1,
        "tool": "taskgate",
        "task": opts.task,
        "platform": plat,
        "windows_only_excluded": excluded,
        "exclude_requires": opts.exclude_requires,
        "exclude_requires_defaulted": exclude_added,
        "task_file": task_file_rel(tf, root),
        "root": root.as_posix(),
        "head": head.strip() if head else None,
        "compiler": (doc or {}).get("compiler") or opts.compiler,
        "jobs": opts.jobs,
        "jobs_source": jobs_source,
        "memory": (doc or {}).get("memory"),
        "change_source": change_src,
        "changed": aff.changed,
        "planned": planned,
        "parts": {pn: part_counts(ids) for pn, ids in parts.items()},
        "total": part_counts(all_ids),
        "ids": {"own": parts["own"], "affected": parts["affected"], "smoke": parts["smoke"]},
        "unknown_extra": unknown_extra,
        "groups": dict(sorted(groups.items())),
        "affected": aff.as_dict(),
        "smoke": smoke.as_dict(),
        "cache": (doc or {}).get("cache"),
        "axtest": {"exit": ax_rc, "wall_s": round(ax_wall, 1), "total_line": (doc or {}).get("total_line"),
                   "lines": [l for l in ax_lines if re.match(r"^(CACHED|VERIFY-SAMPLE|CACHE-|BASELINE|NEW FAILURES|UNKNOWN-ID|WINDOWS-ONLY)", l)]},
        "failing": failing,
        "failures": failures,
        "baseline": {"file": str(baseline), "new_failures": new_fail, "now_passing": base_doc.get("now_passing", []),
                     "ok": not new_fail},
        "weak_native": {"total": len(weak_all), "task_scope": weak_task},
        "tools": tools_res,
        "tools_known_failures": tool_known,
        "archcheck": arch_res,
        "smoke_check": smoke_chk,
        "memgate": memgate,
        "exit": 1 if reasons else 0,
        "reasons": reasons,
    }


def failure_records(results):
    """One record per failing result (state in FAIL_STATES), so that a one-off failure under load can be
    classified after the fact (T449d): id, mode, state (FAIL/XPASS/CRASH/TIMEOUT), exit status of the last
    process (None when no process ran), wall time, the one-line message, the last lines of its output
    (axtest.py --json `tail`, at most 30 lines / 4 KiB) and whether the result came from the cache."""
    out = []
    for r in results:
        if r.get("state") not in FAIL_STATES:
            continue
        out.append({"id": r["id"], "mode": r.get("mode"), "state": r["state"], "exit": r.get("rc"),
                    "secs": round(r.get("ms", 0) / 1000.0, 1), "message": r.get("message", ""),
                    "tail": r.get("tail", ""), "cached": bool(r.get("cached"))})
    out.sort(key=lambda f: (f["id"], f["mode"] or ""))
    return out


SKIPPED_LINES_MAX = 50


def skipped_records(by_id, ids):
    """T449g: one `{"id", "mode", "reason"}` record per SKIP result of `ids` (the runner's skip reason is the
    result `message`), deduplicated and sorted by (id, mode, reason) so the output is deterministic."""
    seen = set()
    for i in ids:
        for r in by_id.get(i, []):
            if r.get("state") == "SKIP":
                seen.add((r["id"], r.get("mode") or "", r.get("message") or ""))
    return [{"id": i, "mode": m, "reason": why} for i, m, why in sorted(seen)]


def skipped_lines(skipped, limit=SKIPPED_LINES_MAX):
    """The markdown "Skipped" section: ids grouped by reason, at most `limit` entries, then a count of the rest."""
    if not skipped:
        return []
    L = ["Skipped (%d):" % len(skipped)]
    by_reason = {}
    shown = skipped[:limit]
    for e in shown:
        by_reason.setdefault(e["reason"], []).append("`%s` [%s]" % (e["id"], e["mode"]))
    for why in sorted(by_reason):
        L.append("- %s: %s" % (why or "(no reason)", ", ".join(by_reason[why])))
    if len(skipped) > limit:
        L.append("- ... %d more skipped (JSON `total.skipped`)" % (len(skipped) - limit))
    L.append("")
    return L


def failure_lines(f):
    """The compact log form of one failure record: a FAILED line, then the indented message/exit/tail."""
    L = ["FAILED %s [%s] %s (%.1fs)" % (f["id"], f["mode"], f["state"], f["secs"])]
    ex = "exit %s" % f["exit"] if f.get("exit") is not None else "no exit status"
    L.append("    %s%s; %s" % (ex, ", cached" if f.get("cached") else "", f.get("message") or "(no message)"))
    for ln in (f.get("tail") or "").splitlines():
        L.append("    | " + ln)
    return L


FAIL_LINE_RE = re.compile(r"^(?:FAIL|ERROR): (\S+) \(([^)]+)\)")


def selftest_failures(d, lines):
    """`tools/tests/<dir>::<unittest id>` of every FAIL/ERROR line of a unittest run."""
    out = set()
    for l in lines:
        m = FAIL_LINE_RE.match(l)
        if m:
            uid = m.group(2)
            if not uid.endswith("." + m.group(1)):
                uid = uid + "." + m.group(1)
            out.add("%s::%s" % (d, uid))
    return sorted(out)


def head_selftest_failures(root, d):
    """Failing self-test ids of `d` in the HEAD version of tools/ (an empty set if that cannot be run)."""
    import shutil
    import zipfile
    tmp = Path(tempfile.mkdtemp(prefix="taskgate-head-"))
    try:
        zpath = tmp / "tools.zip"
        r = subprocess.run(["git", "archive", "--format=zip", "-o", str(zpath), "HEAD", "tools"], cwd=str(root),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            return set()
        with zipfile.ZipFile(str(zpath)) as z:
            z.extractall(str(tmp / "head"))
        script = tmp / "head" / d / "run_selftests.py"
        if not script.is_file():
            return set()
        rc, out, err, _s = run_cmd([sys.executable, str(script)], tmp / "head")
        return set(selftest_failures(d, (out + err).decode("utf-8", "replace").splitlines()))
    except (OSError, zipfile.BadZipFile):
        return set()
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


def task_file_rel(tf, root):
    try:
        return tf.resolve().relative_to(root).as_posix()
    except ValueError:
        return tf.as_posix()


def markdown_smoke_lines(s):
    sc = s["smoke_check"]
    L = ["smoke-check (tests/smoke.list): %s; est. worst-case draw %.0f s" % (
        "OK" if sc["ok"] else "%d PROBLEM(S)%s" % (
            len(sc["problems"]), "" if sc["new_groups_without_pool"] else " (not caused by this change set; not failing)"),
        sc["estimate_s"])]
    for p in sc["problems"]:
        L.append("- SMOKE-CHECK PROBLEM %s" % p)
    for r in sc["reasons"]:
        L.append("- SMOKE-CHECK NEW-GROUP %s" % r)
    return L


def markdown_memgate_lines(m):
    if not m:
        return []
    if not m["ran"]:
        return ["memgate: not run (%s)" % m["reason"]]
    L = ["memgate: %s (exit %s, %.1f s, milestone %s)" % ("PASS" if m["exit"] == 0 else "FAIL", m["exit"], m.get("s", 0),
                                                         m.get("milestone") or "?"), ""]
    L.append(m["markdown"])
    if m["reason"]:
        L.append("- %s" % m["reason"])
    L.append("")
    return L


def markdown(s):
    L = []
    L.append("### taskgate %s (`tools/taskgate.py`), compiler `%s`" % (s["task"], s["compiler"]))
    L.append("")
    L.append("- root `%s`, HEAD `%s`, compiler `%s`, `-j %s` (%s)" % (
        s["root"], (s["head"] or "?")[:12], s["compiler"], s["jobs"], s.get("jobs_source") or "explicit"))
    L.append("- platform `%s`; baseline file `%s`; skipped %d result(s); windows-only ids not selected: %d%s; "
             "exclude-requires %s%s" % (
                 s.get("platform") or "?", s["baseline"]["file"], s["total"]["SKIP"],
                 len(s.get("windows_only_excluded") or []),
                 (" (" + ", ".join("`%s`" % i for i in s["windows_only_excluded"][:20]) + ")")
                 if s.get("windows_only_excluded") else "",
                 ", ".join(s.get("exclude_requires") or []) or "none",
                 " (axiom0-internal defaulted off Windows)" if s.get("exclude_requires_defaulted") else ""))
    mem = s.get("memory")
    if mem and mem.get("budget_bytes") is not None:
        L.append("- memory budget %.1f GB (0.8 x %.1f GB available at start); peak reserved %.1f GB, max %d tests in "
                 "flight, %d oversize test(s) ran alone" % (
                     mem["budget_bytes"] / (1 << 30), (mem.get("available_bytes") or 0) / (1 << 30),
                     (mem.get("max_reserved_bytes") or 0) / (1 << 30), mem.get("max_running") or 0,
                     mem.get("oversize_alone") or 0))
    L.append("- change set: %d file(s) (%s)" % (len(s["changed"]), s["change_source"]))
    for f in s["changed"][:60]:
        L.append("  - `%s`" % f)
    if len(s["changed"]) > 60:
        L.append("  - ... %d more (JSON)" % (len(s["changed"]) - 60))
    if s.get("planned"):
        L.append("- %s" % s["planned"]["line"])
    L.append("- wall time: %.1f s (axtest %.1f s)" % (s.get("wall_s", 0), s["axtest"]["wall_s"]))
    L.append("")
    L.append("| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |")
    L.append("|---|---|---|---|---|---|---|---|")
    for pn in ("own", "affected", "smoke"):
        c = s["parts"][pn]
        L.append("| %s | %d | %d | %d | %d | %d | %d | %d |" % (pn, c["ids"], c["results"], c["PASS"], c["FAIL"], c["SKIP"], c["XFAIL"], c["CACHED"]))
    c = s["total"]
    L.append("| **total (dedup)** | %d | %d | %d | %d | %d | %d | %d |" % (c["ids"], c["results"], c["PASS"], c["FAIL"], c["SKIP"], c["XFAIL"], c["CACHED"]))
    L.append("")
    L.extend(skipped_lines(c["skipped"]))
    L.append("Counts per group:")
    L.append("")
    L.append("| group | ids | failing | parts |")
    L.append("|---|---|---|---|")
    for g, e in s["groups"].items():
        L.append("| %s | %d | %d | %s |" % (g, e["ids"], e["failing"], ", ".join(e["parts"])))
    L.append("")
    a = s["affected"]
    L.append("Affected-set derivation (rule per id; rules in `tools/axtest_affected.py`):")
    L.append("")
    n = 0
    for tid, rs in a["ids"].items():
        n += 1
        if n > DERIVATION_LINES_MAX:
            L.append("- ... %d more ids (JSON `affected.ids`)" % (len(a["ids"]) - DERIVATION_LINES_MAX))
            break
        L.append("- `%s` <- %s%s" % (tid, rs[0], (" (+%d more)" % (len(rs) - 1)) if len(rs) > 1 else ""))
    for t, rs in a["tools"].items():
        L.append("- tool self-tests `%s` <- %s" % (t, rs[0]))
    if not a["ids"] and not a["tools"]:
        L.append("- (empty)")
    if a["noop"]:
        L.append("- no-op (select nothing): %s" % ", ".join("`%s`" % x for x in a["noop"]))
    L.append("- unmatched changed files: %s" % (", ".join("`%s`" % x for x in a["unmatched"]) or "none"))
    for u in a.get("unresolved") or []:
        L.append("- UNRESOLVED (whole group selected): %s" % u)
    for n in a.get("notes") or []:
        L.append("- MAP-NOTE: %s" % n)
    dfr = a.get("deferred") or {}
    if dfr:
        L.append("- deferred to the periodic full run (%d ids, list in JSON `affected.deferred`): %s%s" % (
            len(dfr), ", ".join("`%s`" % x for x in list(dfr)[:20]), " ..." if len(dfr) > 20 else ""))
    L.append("")
    sm = s["smoke"]
    L.append("Smoke: seed=%d, always %s; picks %s" % (sm["seed"], ", ".join("`%s`" % x for x in sm["always"]),
                                                     ", ".join("%s=`%s`" % kv for kv in sm["picks"].items())))
    L.append("")
    cache = s.get("cache") or {}
    if cache:
        L.append("Cache: CACHED %s, miss %s, uncacheable %s, stored %s, dep_source %s, verification sample seed=%s "
                 "n=%s of %s hits, mismatch %s, rejected %s, producer %s" % (
                     cache.get("cached"), cache.get("miss"), cache.get("uncacheable"), cache.get("stored"),
                     cache.get("dep_source"), cache.get("sample_seed"), cache.get("sample_n"), cache.get("hits"),
                     " ".join(cache.get("mismatch") or []) or "none", cache.get("rejected") or {},
                     (cache.get("producer") or {}).get("origin")))
    else:
        L.append("Cache: not used")
    w = s["weak_native"]
    L.append("WEAK-NATIVE: %d in the run; %d in the task's own/changed tests%s" % (
        w["total"], len(w["task_scope"]), (": " + " ".join(w["task_scope"])) if w["task_scope"] else ""))
    b = s["baseline"]
    L.append("Baseline (`%s`): %s%s" % (b["file"], "BASELINE OK" if b["ok"] else "NEW FAILURES: " + " ".join(b["new_failures"]),
                                       ("; BASELINE NOW PASSING: " + " ".join(b["now_passing"])) if b["now_passing"] else ""))
    L.append("Failing ids: %s" % (" ".join(s["failing"]) or "none"))
    for f in s.get("failures", []):
        L.extend(failure_lines(f))
    if s["tools"]:
        L.append("Tool self-tests: " + "; ".join("`%s` %s (%s, %.1f s)" % (t["dir"], t["state"], t["detail"], t["s"]) for t in s["tools"]))
        for t in s["tools"]:
            for f in t.get("known", []):
                L.append("- known tool self-test failure (fails at HEAD too / baseline): `%s`" % f)
            for f in t.get("new", []):
                L.append("- NEW tool self-test failure: `%s`" % f)
    ar = s["archcheck"]
    L.append("archcheck: %s (exit %s) %s" % ("clean" if ar["clean"] else "NOT CLEAN", ar["exit"], " | ".join(ar["tail"][-2:])))
    L.extend(markdown_smoke_lines(s))
    L.extend(markdown_memgate_lines(s.get("memgate")))
    L.append("axtest: `%s` (exit %s)" % (s["axtest"]["total_line"], s["axtest"]["exit"]))
    L.append("")
    L.append("TASKGATE %s exit=%d%s" % (s["task"], s["exit"], (" (" + "; ".join(s["reasons"]) + ")") if s["reasons"] else ""))
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())
