#!/usr/bin/env python3
"""Certification measurements of the ADR-0064 D2 budgets B1-B7 (T790; SPEC-76 AXS-MEM-002, REQ-OWNER-012).

    python tests/perf/memory/certify.py --build-dir build --csv OUT.csv [--runs 3] [--groups small,b7,cref,self]

Run from inside a snapshot whose `<build-dir>` was built by `tools/build_axiomc.py --stage 3`. Every measurement is one
compile at a time and appends one CSV row, so an interrupted campaign keeps what it measured. Unlike `tools/memgate.py`
(which takes the minimum RSS of its runs) every run is recorded; the median, spread and verdict are printed at the end.

Groups: `small` = B1-B4 (corpus.json); `b7` = 300 MiB streaming link (tests/link/large_image oracle, which also runs the
linked image and checks its checksum); `cref` = GCC cc1 -O1/-O2 and clang -O1 on the preprocessed
`bootstrap/axiom0/src/types/typeck.c` (the ADR reference TU); `self` = B5 and B6, alternating a default and a
`--low-memory` self-build so that the B6 wall ratio compares neighbours in time under similar machine load.

RSS is `max(PeakWorkingSetSize, PeakPagefileUsage)` (ADR-0064 D1); for B6 it is the simultaneous peak of the parent and
its per-unit child processes (Win32 job object, tools/bootstrap.py). `busy_pct` is the CPU use of the whole machine during
the run (the measured compile included: one busy thread of 8 is about 12.5 %) and `other_heavy` lists other compiler/test
processes seen at the start, so a loaded machine is visible in the data. Exit 0 = every measured budget met, 1 = missed.
Python 3 standard library only; Windows only.
"""

import argparse
import csv
import ctypes
import datetime
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import bootstrap  # noqa: E402
import memgate  # noqa: E402

FIELDS = ["workload", "run", "started", "rss_mb", "ws_mb", "commit_mb", "heap_peak_bytes", "arenas_bytes", "wall_s",
          "busy_pct", "free_ram_mb", "other_heavy", "sha256"]
B6_CAP_MB = 512.0
B6_WALL_RATIO = 2.0
B7_CAP_MB = 372.0       # 300 MiB largest input section + 64 MiB + 8 MiB table allowance (large_image_oracle.py)
HEAVY_RE = re.compile(r"^(axiom\w*|cc1|clang|gcc|ld|cmake|ninja|qemu[\w-]*)\.exe$", re.I)


def system_times():
    """(idle, total) CPU time of the machine, in 100 ns units."""
    idle, kern, user = (ctypes.c_ulonglong() for _ in range(3))
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user))
    return idle.value, kern.value + user.value      # kernel time includes idle time


def other_heavy():
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    names = [r[0] for r in csv.reader(out.decode("utf-8", "replace").splitlines()) if r]
    return "+".join(sorted(n for n in names if HEAVY_RE.match(n))) or "none"


class Campaign:
    def __init__(self, path):
        self.path = Path(path)
        self.rows = []
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.is_file():
            with self.path.open("w", encoding="utf-8", newline="\n") as f:
                csv.writer(f, lineterminator="\n").writerow(FIELDS)

    def measure(self, workload, run, fn):
        row = {"workload": workload, "run": run, "started": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "free_ram_mb": bootstrap.available_physical_bytes() >> 20, "other_heavy": other_heavy()}
        i0, t0 = system_times()
        w0 = time.perf_counter()
        nums = fn()
        row["wall_s"] = "%.2f" % (time.perf_counter() - w0)
        i1, t1 = system_times()
        row["busy_pct"] = "%.0f" % (100.0 * (1 - (i1 - i0) / max(1, t1 - t0)))
        if "error" in nums:
            sys.exit("certify: %s run %d failed: %s" % (workload, run, nums["error"]))
        row.update({k: v for k, v in nums.items() if k in FIELDS})
        for k in ("rss_mb", "ws_mb", "commit_mb"):
            if k in row:
                row[k] = "%.1f" % float(row[k])
        self.rows.append(row)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            csv.DictWriter(f, FIELDS, restval="", lineterminator="\n").writerow(row)
        print("certify: " + json.dumps(row, sort_keys=True), flush=True)


def peak_of(cmd, cwd=None):
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = p.communicate()
    ws, cm = bootstrap.query_peak_memory_bytes(int(p._handle))
    if p.returncode != 0:
        return {"error": "%s: rc=%d %s" % (cmd[0], p.returncode, err.decode("utf-8", "replace")[-400:])}
    return {"ws_mb": ws / 1048576.0, "commit_mb": cm / 1048576.0, "rss_mb": max(ws, cm) / 1048576.0}


def small(c, compiler, runs, tmp):
    corpus = json.loads((ROOT / "tests/perf/memory/corpus.json").read_text(encoding="utf-8"))
    for wl in memgate.select_workloads(corpus, "small"):
        for i in range(1, runs + 1):
            c.measure(wl["id"], i, lambda: memgate.measure_compile(compiler, wl, ROOT, tmp, 1, 600))


def b7(c, compiler, runs, tmp):
    def one():
        r = subprocess.run([sys.executable, str(ROOT / "tests/link/large_image/large_image_oracle.py"), str(compiler),
                            str(tmp), str(ROOT), "--no-budget"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode("utf-8", "replace")
        m = re.search(r"rss_mb=([\d.]+) heap_peak_mb=([\d.]+)", out)
        if r.returncode != 0 or not m:
            return {"error": out[-400:]}
        return {"rss_mb": float(m.group(1)), "heap_peak_bytes": int(float(m.group(2)) * 1048576)}
    for i in range(1, runs + 1):
        c.measure("b7_large_image", i, one)


def cref(c, runs, tmp):
    tu = Path(tmp) / "typeck.i"
    src = ROOT / "bootstrap/axiom0/src"
    subprocess.run(["gcc", "-std=c11", "-E", "-I%s" % src, str(src / "types/typeck.c"), "-o", str(tu)], check=True)
    print("certify: reference TU has %d lines" % len(tu.read_bytes().splitlines()))
    cc1 = subprocess.run(["gcc", "-print-prog-name=cc1"], stdout=subprocess.PIPE, check=True).stdout.decode().strip()
    out = str(Path(tmp) / "typeck.out")
    cmds = [("cref_gcc_cc1_O1", [cc1, "-quiet", "-std=c11", "-fpreprocessed", "-O1", str(tu), "-o", out]),
            ("cref_gcc_cc1_O2", [cc1, "-quiet", "-std=c11", "-fpreprocessed", "-O2", str(tu), "-o", out]),
            ("cref_clang_O1", ["clang", "-std=c11", "-w", "-O1", "-c", str(tu), "-o", out])]
    for name, cmd in cmds:
        for i in range(1, runs + 1):
            c.measure(name, i, lambda: peak_of(cmd))


def selfbuild(c, compiler, runs, tmp, build_dir):
    bundle_text = (build_dir / "dir_stage3_O1" / "axiomc_bundle.ax").read_bytes()
    env = bootstrap.clean_bootstrap_env()

    def one(low):
        def fn():
            d = Path(tmp) / ("self_lm" if low else "self")
            d.mkdir(exist_ok=True)
            bundle = d / "axiomc_bundle.ax"
            bundle.write_bytes(bundle_text)
            r = bootstrap.run_stage_build("certify_selfbuild_O1", str(compiler), str(bundle), str(d / "axiomc3.exe"),
                                          str(ROOT / "std"), bootstrap.DEFAULT_STACK_RESERVE, "O1", False, str(d), env,
                                          low_memory=low)
            if r["rc"] != 0:
                return {"error": r["stderr"][-600:]}
            return {"rss_mb": r["peak_mb"], "ws_mb": r["peak_ws_mb"], "commit_mb": r["peak_commit_mb"],
                    "sha256": r["sha256"][:16]}
        return fn
    for i in range(1, runs + 1):
        c.measure("b5_selfbuild_O1", i, one(False))
        c.measure("b6_selfbuild_low_memory", i, one(True))


def summary(rows):
    caps = json.loads((ROOT / "tests/perf/memory/caps.json").read_text(encoding="utf-8"))["milestones"]["M2"]
    limits = {k: v["rss_mb"] for k, v in caps.items()}
    limits.update({"b6_selfbuild_low_memory": B6_CAP_MB, "b7_large_image": B7_CAP_MB})
    groups = {}
    for r in rows:
        groups.setdefault(r["workload"], []).append(r)
    ok = True
    print("| workload | n | rss MB median (min-max) | wall s median (min-max) | cap MB | verdict |\n|---|---|---|---|---|---|")
    for w, rs in groups.items():
        mem = [float(r["rss_mb"]) for r in rs]
        wall = [float(r["wall_s"]) for r in rs]
        cap = limits.get(w)
        good = cap is None or max(mem) <= cap       # the worst run must fit, not only the median
        ok = ok and good
        print("| %s | %d | %.1f (%.1f-%.1f) | %.2f (%.2f-%.2f) | %s | %s |" % (
            w, len(rs), statistics.median(mem), min(mem), max(mem), statistics.median(wall), min(wall), max(wall),
            "-" if cap is None else "%g" % cap, "info" if cap is None else "PASS" if good else "FAIL"))
    b5, b6 = groups.get("b5_selfbuild_O1"), groups.get("b6_selfbuild_low_memory")
    if b5 and b6:
        ratio = statistics.median(float(r["wall_s"]) for r in b6) / statistics.median(float(r["wall_s"]) for r in b5)
        good = ratio <= B6_WALL_RATIO
        ok = ok and good
        print("B6 wall ratio (median low-memory / median default): %.2f (cap %.1f) %s" % (ratio, B6_WALL_RATIO, "PASS" if good else "FAIL"))
        print("B6 pairwise ratios: %s" % " ".join("%.2f" % (float(b["wall_s"]) / float(a["wall_s"])) for a, b in zip(b5, b6)))
    print("CERTIFY %s" % ("PASS" if ok else "FAIL"))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build-dir", default="build")
    ap.add_argument("--csv", required=True, help="rows are appended to this file")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--groups", default="small,b7,cref,self")
    ap.add_argument("--summary-only", action="store_true", help="print the summary of an existing CSV")
    a = ap.parse_args()
    if a.summary_only:
        with open(a.csv, encoding="utf-8", newline="") as f:
            return 0 if summary(list(csv.DictReader(f))) else 1
    build_dir = Path(a.build_dir).resolve()
    compiler = build_dir / "axiomc2.exe"
    c = Campaign(a.csv)
    with tempfile.TemporaryDirectory(prefix="certify-") as tmp:
        for g in a.groups.split(","):
            if g == "small":
                small(c, compiler, a.runs, tmp)
            elif g == "b7":
                b7(c, compiler, a.runs, tmp)
            elif g == "cref":
                cref(c, a.runs, tmp)
            elif g == "self":
                selfbuild(c, compiler, a.runs, tmp, build_dir)
            else:
                ap.error("unknown group %s" % g)
    return 0 if summary(c.rows) else 1


if __name__ == "__main__":
    sys.exit(main())
