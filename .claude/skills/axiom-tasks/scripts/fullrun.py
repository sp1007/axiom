#!/usr/bin/env python3
"""Periodic 2-tier suite sweep bookkeeping (owner decisions 2026-11-13, updated 2026-11-14).

  fullrun.py due            exit 0 and print the reason + tier when a sweep is due and none runs;
                            exit 1 when nothing is due; exit 3 when one is already running
  fullrun.py start [--full] mark a run as started on HEAD (prints the run number n; records mode
                            'full-nocache' at phase gates / --full, else 'non-selfhost')
  fullrun.py finish --clean the run found no new failing id: last_full_commit := the run's commit
  fullrun.py finish         the run is over but found regressions: keep the old reference commit
  fullrun.py non-selfhost-ids <out-file> [--root <dir>]
                            write all non-selfhost test ids (+ selfhost/bundles_current.test) to <out-file>
  fullrun.py show
  fullrun.py plan [--full]  dry run: print the tier that would run and its steps (incl. memgate); records nothing
  fullrun.py memgate --build-log <log> [--build-log <log2>] [--compiler PATH] [--root DIR]
                     [--build-log-low-memory <log>] [--bundle FILE]
                            run `tools/memgate.py --corpus full` (T781/T793: memory baseline + ratchet, B1-B6; B5 comes
                            from the fixed-point build log of the sweep, B6 is one `--low-memory` self-build of the
                            bundle that build left next to the compiler) and record the result in the running sweep

Tiers (owner decision 2026-11-14):
  - Tier 1 ('non-selfhost'): triggered every `threshold` (default 25) accepted tasks; runs all
    non-selfhost tests + selfhost/bundles_current.test with cache enabled (`--gate -j 2`).
  - Tier 2 ('full-nocache'): triggered when a phase-gate commit (`T3<nn>:`) was accepted or with
    `start --full`; runs the entire suite incl. `tests/selfhost/**` with `--no-cache -j 2`.
Both tiers also run `memgate --corpus full` (T781, ADR-0064 D6): a sweep started by this version carries
`memgate_required`, and `finish --clean` is refused until `fullrun.py memgate` recorded a PASS for it
(`--skip-memgate` overrides, logged in the state file; a failing memgate is a regression like a failing test).
Since T793 a sweep also carries `b6_required`: the recorded memgate must contain a passing B6
(`b6_selfbuild_low_memory`, 512 MB under M2), so `finish --clean` is refused without that measurement.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), *[".."] * 4))
STATE = os.path.join(ROOT, "_workspaces", "fullrun-state.json")
DEFAULT_THRESHOLD = 25
B6_ID = "b6_selfbuild_low_memory"


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, check=True).stdout.strip()


def load():
    with open(STATE, encoding="utf-8") as f:
        return json.load(f)


def save(st):
    with open(STATE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(st, f, indent=2)
        f.write("\n")


def accepted_since(st):
    ref = st.get("last_full_commit") or st.get("baseline_commit_for_count")
    subjects = git("log", "--format=%s", f"{ref}..HEAD").splitlines()
    tasks = [s for s in subjects if re.match(r"^T\d+[a-z]?:", s)]
    gates = [s for s in tasks if re.match(r"^T3\d\d:", s)]
    return ref, len(tasks), gates


def write_non_selfhost_ids(out_path, repo_root):
    axtest = os.path.join(repo_root, "tools", "axtest.py")
    res = subprocess.run(
        [sys.executable, axtest, "--root", repo_root, "--exclude-requires", "axiom0-internal", "--list"],
        capture_output=True, text=True, check=True, encoding="utf-8"
    )
    seen = set()
    ids = []
    for line in res.stdout.splitlines():
        parts = line.split()
        if not parts:
            continue
        tid = parts[0]
        if tid not in seen and (not tid.startswith("selfhost/") or tid == "selfhost/bundles_current.test"):
            seen.add(tid)
            ids.append(tid)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        for tid in ids:
            f.write(tid + "\n")
    print(f"wrote {len(ids)} ids to {out_path}")
    return 0


EXE = ".exe" if os.name == "nt" else ""


def plan(st, full):
    """Dry run: the tier a `start` would record and the steps of the sweep, memgate included."""
    _ref, n, gates = accepted_since(st)
    mode = "full-nocache" if (full or gates) else "non-selfhost"
    me = os.path.relpath(os.path.abspath(__file__), ROOT).replace(os.sep, "/")
    print("plan (dry run, nothing recorded): tier %s on HEAD %s; %d task(s) accepted since the last sweep"
          % (mode, git("rev-parse", "HEAD")[:12], n))
    print(f"  1. python {me} start{' --full' if mode == 'full-nocache' else ''}")
    if mode == "full-nocache":
        print("  2. python tools/axtest.py --no-cache -j 2 --exclude-requires axiom0-internal "
              "--baseline _workspaces/baseline-failures.txt --json ...")
    else:
        print(f"  2. python {me} non-selfhost-ids <ids-file> --root .  then  python tools/axtest.py --id-file <ids-file> "
              "--gate -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json ...")
    print("  3. python tools/build_axiomc.py --out build --stage 3 --opt O1 > <build-log>   (the fixed-point build; B5 source: a stage reused from the cache has no peak)")
    print(f"  4. python {me} memgate --build-log <build-log> --compiler build/axiomc2{EXE}   "
          "(= tools/memgate.py --corpus full: B1-B4 compiled + B5 from the log + B6 --low-memory self-build, 13-18 min, alone; "
          "baseline x1.02 deterministic, x1.15 RSS, milestone caps)")
    print(f"  5. python {me} finish --clean   (refused unless step 4 recorded a PASS)")
    return 0


def run_memgate(st, args):
    """`fullrun.py memgate`: run memgate --corpus full and record the result in the running sweep."""
    import tempfile
    root, compiler, logs, passthrough = ROOT, None, [], []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--root", "--compiler", "--build-log", "--build-log-low-memory", "--bundle") and i + 1 < len(args):
            if a in ("--build-log-low-memory", "--bundle"):
                passthrough += [a, os.path.abspath(args[i + 1])]
            elif a == "--root":
                root = os.path.abspath(args[i + 1])
            elif a == "--compiler":
                compiler = args[i + 1]
            else:
                logs.append(args[i + 1])
            i += 2
        else:
            print(f"fullrun.py memgate: unexpected argument {a!r}", file=sys.stderr)
            return 2
    if not logs:
        print("fullrun.py memgate: --build-log <log of the fixed-point build_axiomc.py run> is required (B5)", file=sys.stderr)
        return 2
    script = os.path.join(root, "tools", "memgate.py")
    fd, jpath = tempfile.mkstemp(prefix="fullrun-memgate-", suffix=".json")
    os.close(fd)
    cmd = [sys.executable, script, "--corpus", "full", "--root", root, "--json-out", jpath]
    if compiler:
        cmd += ["--compiler", compiler]
    for lg in logs:
        cmd += ["--build-log", os.path.abspath(lg)]
    cmd += passthrough
    rc = subprocess.run(cmd, cwd=root).returncode
    failing, milestone, passed = [], None, []
    try:
        with open(jpath, encoding="utf-8") as f:
            doc = json.load(f)
        failing = [r["id"] for r in doc.get("rows", []) if r["status"] == "FAIL"]
        passed = [r["id"] for r in doc.get("rows", []) if r["status"] == "PASS"]
        milestone = doc.get("milestone")
    except (OSError, ValueError):
        pass
    finally:
        try:
            os.remove(jpath)
        except OSError:
            pass
    run = st.get("running")
    if run:
        run["memgate"] = {"exit": rc, "failing": failing, "milestone": milestone, "b6_pass": B6_ID in passed,
                          "at": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}
        save(st)
    else:
        print("fullrun.py memgate: no sweep is running; the result is not recorded", file=sys.stderr)
    return rc


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    st = load()
    threshold = int(st.get("threshold", DEFAULT_THRESHOLD))
    if cmd == "show":
        ref, n, gates = accepted_since(st)
        print(json.dumps(st, indent=2))
        print(f"accepted since {ref}: {n}/{threshold}; phase gates among them: {len(gates)}")
        return 0
    if cmd == "due":
        if st.get("running"):
            mode = st["running"].get("mode", "full-nocache")
            print(f"full run {st['running']['n']} ({mode}) already running since {st['running']['since']}")
            return 3
        ref, n, gates = accepted_since(st)
        if gates:
            print(f"due (full-nocache): phase gate accepted ({gates[0]}) ; {n} tasks since {ref[:8]}")
            return 0
        if n >= threshold:
            print(f"due (non-selfhost): {n} tasks accepted since {ref[:8]} (threshold {threshold})")
            return 0
        print(f"not due: {n}/{threshold} tasks since {ref[:8]}")
        return 1
    if cmd == "start":
        if st.get("running"):
            print("a full run is already running", file=sys.stderr)
            return 3
        _ref, _n, gates = accepted_since(st)
        mode = "full-nocache" if ("--full" in sys.argv or gates) else "non-selfhost"
        n = int(st.get("runs_started", 0)) + 1
        st["runs_started"] = n
        st["running"] = {
            "n": n,
            "mode": mode,
            "memgate_required": True,
            "b6_required": True,
            "commit": git("rev-parse", "HEAD"),
            "since": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        save(st)
        print(n)
        return 0
    if cmd == "finish":
        run = st.get("running")
        if not run:
            print("no full run is running", file=sys.stderr)
            return 1
        if "--clean" in sys.argv:
            mg = run.get("memgate")
            b6_missing = bool(run.get("b6_required") and mg and mg.get("exit") == 0 and not mg.get("b6_pass"))
            if run.get("memgate_required") and (not (mg and mg.get("exit") == 0) or b6_missing):
                if "--skip-memgate" in sys.argv:
                    run["memgate_skipped"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
                else:
                    if b6_missing:
                        why = "memgate did not measure B6 (%s)" % B6_ID
                    elif mg:
                        why = "memgate FAILED (%s)" % " ".join(mg.get("failing") or ["see its output"])
                    else:
                        why = "memgate was not run"
                    print("finish --clean refused: %s for sweep %s. Run `fullrun.py memgate --build-log <fixed-point build log>` "
                          "(fix or baseline-ratchet a regression), or pass --skip-memgate." % (why, run["n"]), file=sys.stderr)
                    return 1
            st["last_full_commit"] = run["commit"]
            st["last_full_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            st["last_full_mode"] = run.get("mode", "non-selfhost")
        st["running"] = None
        save(st)
        print("finished", "(clean)" if "--clean" in sys.argv else "(regressions: reference commit kept)")
        return 0
    if cmd == "plan":
        return plan(st, "--full" in sys.argv)
    if cmd == "memgate":
        return run_memgate(st, sys.argv[2:])
    if cmd == "non-selfhost-ids":
        if len(sys.argv) < 3:
            print("usage: fullrun.py non-selfhost-ids <out-file> [--root <dir>]", file=sys.stderr)
            return 2
        out_path = sys.argv[2]
        repo_root = ROOT
        if "--root" in sys.argv:
            idx = sys.argv.index("--root")
            if idx + 1 < len(sys.argv):
                repo_root = sys.argv[idx + 1]
        return write_non_selfhost_ids(out_path, repo_root)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
