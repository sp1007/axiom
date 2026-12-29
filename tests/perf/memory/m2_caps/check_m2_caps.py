#!/usr/bin/env python3
"""T790 QA: the final memory budgets of ADR-0064 D2 / SPEC-76 AXS-MEM-002 are in force and cannot be relaxed silently.

usage: check_m2_caps.py <repo_root> <tmp_dir>      (no compiler involved)

1. caps.json: every final budget is present in M2 with a value <= the ADR number, the active milestone enforces it, and
   the axiom0 cap is still 4608 MB. 2. baseline.json fits below the active caps. 3. The real memgate with the real
   caps passes a workload exactly at its cap and fails it 0.1 MB above, for every capped workload (the ratchet is
   neutralised: the baseline equals the measurement). 4. certify.py: the recorded campaign passes, has three runs per
   budget, and each of B1-B7 plus the B6 wall ratio fails on a single over-limit change.
"""

import contextlib
import copy
import csv
import io
import json
import os
import subprocess
import sys
from pathlib import Path

FINAL = {"b1_hello_O0": 32, "b1_hello_O1": 32, "b2_json_fmt_O1": 64, "b3_intrinsic_ops_O1": 128, "b4_gen_large_O1": 192,
         "b5_selfbuild_O1": 1024}
CERTIFY_ONLY = {"b6_selfbuild_low_memory": 512, "b7_large_image": 372}


def expect(cond, msg):
    if not cond:
        sys.exit("m2-caps: " + msg)


def main():
    root, tmp = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    tmp.mkdir(parents=True, exist_ok=True)
    mem = root / "tests" / "perf" / "memory"
    caps = json.loads((mem / "caps.json").read_text(encoding="utf-8"))
    base = json.loads((mem / "baseline.json").read_text(encoding="utf-8"))
    active = dict(caps["always"], **caps["milestones"][caps["active"]])
    expect(active.get("b5_axiom0_stage1", {}).get("rss_mb", 1e9) <= 4608, "axiom0 -> axiomc1 cap relaxed or missing")
    for wid, mb in FINAL.items():
        for name, table in (("M2", caps["milestones"]["M2"]), ("active", active)):
            expect(table.get(wid, {}).get("rss_mb", 1e9) <= mb, "%s: %s cap relaxed or missing (budget %d MB)" % (wid, name, mb))
    for wid, lim in active.items():
        expect(base["workloads"][wid]["rss_mb"] <= lim["rss_mb"], "%s: baseline above its cap" % wid)

    fake = tmp / "baseline.json"
    env = {k: v for k, v in os.environ.items() if not k.startswith("MEMGATE_")}
    for over in ([None] + sorted(active)):
        doc = copy.deepcopy(base)
        for wid, lim in active.items():
            doc["workloads"][wid]["rss_mb"] = lim["rss_mb"] + (0.1 if wid == over else 0.0)
            # T651r platform sections override the shared numbers on their host; mirror the
            # synthetic values there too or the cap probe measures the recorded baseline instead.
            for plat in doc.get("platforms", {}).values():
                if wid in plat.get("workloads", {}):
                    plat["workloads"][wid]["rss_mb"] = doc["workloads"][wid]["rss_mb"]
        fake.write_text(json.dumps(doc), encoding="utf-8")
        r = subprocess.run([sys.executable, str(root / "tools" / "memgate.py"), "--root", str(root), "--corpus", "full", "--fake",
                            "--baseline", str(fake)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        last = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1]
        if over is None:
            expect(r.returncode == 0 and last.startswith("MEMGATE PASS"), "values exactly at the caps must pass: " + last)
        else:
            expect(r.returncode == 1 and last.startswith("MEMGATE FAIL") and last.endswith(": %s)" % over),
                   "%s 0.1 MB above its cap must fail alone: rc=%d %s" % (over, r.returncode, last))

    sys.path.insert(0, str(mem))
    import certify

    def verdict(rows):
        with contextlib.redirect_stdout(io.StringIO()):
            return certify.summary(rows)

    with (mem / "m2_certification.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    limits = dict(FINAL, **CERTIFY_ONLY)
    for wid in limits:
        expect(sum(r["workload"] == wid for r in rows) >= 3, "%s: fewer than three recorded runs" % wid)
    expect(verdict(rows), "the recorded certification does not pass")
    for wid, mb in limits.items():
        for value, want in ((mb, True), (mb + 0.1, False)):
            changed = copy.deepcopy(rows)
            next(r for r in changed if r["workload"] == wid)["rss_mb"] = "%.1f" % value      # one run only
            expect(verdict(changed) is want, "certify: %s at %.1f MB must be %s" % (wid, value, "PASS" if want else "FAIL"))
    for low, want in ((200.0, True), (201.0, False)):
        changed = copy.deepcopy(rows)
        for r in changed:
            if r["workload"] == "b5_selfbuild_O1":
                r["wall_s"] = "100.0"
            elif r["workload"] == "b6_selfbuild_low_memory":
                r["wall_s"] = "%.1f" % low
        expect(verdict(changed) is want, "certify: wall ratio %.2f must be %s" % (low / 100, "PASS" if want else "FAIL"))
    print("m2-caps checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
