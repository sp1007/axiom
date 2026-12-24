#!/usr/bin/env python3
"""compile_speed - how long the compiler takes, per stage, and which stage grows faster than its input (T799).

    python tools/bench/compile_speed/compile_speed.py [--compiler [NAME=]PATH ...] [--workload ID ...] [--runs N]
                                                      [--bundle FILE] [--opt O0|O1|O2] [--json-out FILE]

Workloads (default: hello json_fmt scale):
    hello      a one-function program
    json_fmt   examples/json_fmt
    scale      a synthetic program of 1x, 2x and 4x size (functions, structs, impls, generics, calls between them);
               the table gives the growth exponent of every stage: 1.0 is linear, 2.0 is quadratic
    bundle     the compiler itself: the `axiomc_bundle.ax` of a finished build (--bundle, or the one next to the compiler)

Every run is a fresh process of `build -O<n> --time-passes`. CPU time (user + kernel) is the number to compare: wall
time depends on what else the machine does. With several --compiler the runs alternate A B B A ..., and the outputs of
all runs of one workload must be byte-identical (`output` column); a difference is reported and exits 1.
Stage times are the compiler's own wall-clock timers of the run with the least CPU time.
A compiler that runs out of memory crashes, so every run first waits for --min-free-mb of free memory.
Exit: 0 measured, 1 a compile failed or outputs differ, 2 usage. Python 3 standard library only; Windows and Linux.
"""
import argparse
import ctypes
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
WINDOWS = os.name == "nt"
STAGES = ("source", "lex", "parse", "resolve", "hir", "typeck", "own", "mono", "build")
SCALE_UNITS = 200


def scale_program(units):
    """A valid program whose functions, types, impls, generic calls and path expressions all grow with `units`."""
    out = ["trait Weigh {", "    fn weigh(self: view<Self>) -> i32", "}", "",
           "fn pick<T>(first: bool, a: T, b: T) -> T {", "    if first { a } else { b }", "}", ""]
    for i in range(units):
        prev = "part_%d(n - 1, k)" % (i - 1) if i else "k"
        out += [
            "const LIMIT_%d: i32 = %d" % (i, i % 97 + 3),
            "struct Item%d {" % i, "    a: i32,", "    b: i32,", "}",
            "impl Item%d {" % i,
            "    fn sum(self: view<Self>) -> i32 {", "        self.a + self.b", "    }", "}",
            "impl Weigh for Item%d {" % i,
            "    fn weigh(self: view<Self>) -> i32 {", "        (self.a ^ self.b) & 1023", "    }", "}",
            "fn part_%d(n: i32, k: i32) -> i32 {" % i,
            "    if n <= 0 { return k }",
            "    let it = Item%d { a: n & 255, b: k & 255 }" % i,
            "    let mut acc = it.sum() + it.weigh()",
            "    let mut j = 0",
            "    while j < LIMIT_%d {" % i,
            "        let step = pick<i32>(j < n, j, n)",
            "        acc = (acc + step * 3) & 65535",
            "        j = j + 1",
            "    }",
            "    let rest = %s" % prev,
            "    (acc ^ rest) & 65535",
            "}", ""]
    out += ["fn main() -> i32 {", "    part_%d(3, 7) & 63" % (units - 1), "}", ""]
    return "\n".join(out)


class _Pmc(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [
        (n, ctypes.c_size_t) for n in ("peak_ws", "ws", "qpp", "qp", "qpn", "qn", "pagefile", "peak_pagefile")]


def run_child(cmd, cwd):
    """(exit code, output text, CPU seconds, wall seconds, peak memory in MB) of one process."""
    with tempfile.TemporaryFile() as log:
        t0 = time.perf_counter()
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=cwd)
        if WINDOWS:
            p.wait()
            wall = time.perf_counter() - t0
            k = ctypes.windll.kernel32
            h = ctypes.c_void_p(int(p._handle))
            t = [ctypes.c_uint64() for _ in range(4)]
            k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
            cpu = (t[2].value + t[3].value) / 1e7
            pmc = _Pmc()
            pmc.cb = ctypes.sizeof(pmc)
            k.K32GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
            peak = pmc.peak_ws / 1048576.0
        else:
            _, status, ru = os.wait4(p.pid, 0)
            wall = time.perf_counter() - t0
            p.returncode = os.waitstatus_to_exitcode(status)
            cpu, peak = ru.ru_utime + ru.ru_stime, ru.ru_maxrss / 1024.0
        log.seek(0)
        return p.returncode, log.read().decode("utf-8", "replace"), cpu, wall, peak


def free_mb():
    """Memory that a new process can still allocate, in MB (Windows: free commit)."""
    if WINDOWS:
        st = (ctypes.c_uint64 * 8)()
        ctypes.cast(st, ctypes.POINTER(ctypes.c_uint32))[0] = 64
        ctypes.windll.kernel32.GlobalMemoryStatusEx(st)
        return st[4] / 1048576.0   # ullAvailPageFile
    with open("/proc/meminfo", encoding="ascii") as f:
        return int(re.search(r"^MemAvailable:\s+(\d+)", f.read(), re.M).group(1)) / 1024.0


def wait_for_memory(need_mb):
    said = False
    while free_mb() < need_mb:
        if not said:
            print("compile_speed: waiting for %d MB of free memory (%d MB now)" % (need_mb, free_mb()), file=sys.stderr, flush=True)
            said = True
        time.sleep(5)


def parse_stages(text):
    top = {m[0]: float(m[1]) for m in re.findall(r"^time: (\w+)\s+([0-9.]+)s", text, re.M)}
    sub = {"%s.%s" % (m[0], m[1]): float(m[2]) for m in re.findall(r"^time-(\w+): (\w+)\s+([0-9.]+)s", text, re.M)}
    return top, sub


def measure(compilers, wid, src, opt, runs, tmp, std_root, need_mb):
    """{compiler name: result} of `runs` runs each, alternating."""
    res = {n: {"cpu": [], "wall": [], "peak_mb": 0.0, "sha": set()} for n, _ in compilers}
    names = list(compilers)
    for r in range(runs):
        for name, path in (names if r % 2 == 0 else names[::-1]):
            exe = os.path.join(tmp, "out.exe")
            cmd = [path, "build", src, "-o", exe, "-" + opt, "--std-root", std_root, "--stack-reserve", "67108864", "--time-passes"]
            wait_for_memory(need_mb)
            rc, text, cpu, wall, peak = run_child(cmd, tmp)
            if rc != 0 or not os.path.exists(exe):
                errs = [ln for ln in text.splitlines() if ln.startswith("error")][:5] or text.splitlines()[-5:]
                raise SystemExit("compile_speed: %s with `%s` failed (exit %s, %d MB of memory free now)\n  %s" % (
                    wid, name, rc if 0 <= rc < 256 else hex(rc & 0xFFFFFFFF), free_mb(), "\n  ".join(errs)))
            with open(exe, "rb") as f:
                sha = hashlib.sha256(f.read()).hexdigest()
            os.remove(exe)
            d = res[name]
            if not d["cpu"] or cpu < min(d["cpu"]):
                d["stages"], d["sub"] = parse_stages(text)
                d["best_wall"] = wall
            d["cpu"].append(cpu)
            d["wall"].append(wall)
            d["peak_mb"] = max(d["peak_mb"], peak)
            d["sha"].add(sha)
    return res


def growth(t1, t2):
    """Exponent e of time ~ size^e for a doubling; None when the times are too small to mean anything."""
    return None if t1 < 0.02 or t2 < 0.02 else math.log(t2 / t1, 2)


def find_bundle(compiler):
    d = os.path.dirname(os.path.abspath(compiler))
    for sub in ("dir_stage3_O1", "dir_stage2_O1"):
        p = os.path.join(d, sub, "axiomc_bundle.ax")
        if os.path.exists(p):
            return p
    return None


def print_table(rows):
    print("%-14s %-10s %4s %9s %8s %8s %6s  %s" % ("workload", "compiler", "runs", "cpu min", "spread", "wall", "MB", "stage shares (% of wall)"))
    for r in rows:
        total = r["best_wall"] or 1.0
        shares = sorted(((r["stages"].get(s, 0.0) / total * 100, s) for s in STAGES), reverse=True)
        txt = " ".join("%s %.0f" % (s, p) for p, s in shares if p >= 0.5)
        print("%-14s %-10s %4d %8.2fs %7.1f%% %7.2fs %6.0f  %s | sum %.0f" % (
            r["workload"], r["compiler"], len(r["cpu"]), min(r["cpu"]), (max(r["cpu"]) / max(min(r["cpu"]), 1e-9) - 1) * 100,
            min(r["wall"]), r["peak_mb"], txt, sum(p for p, _ in shares)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    exe = "axiomc2.exe" if WINDOWS else "axiomc2"
    ap.add_argument("--compiler", action="append", metavar="[NAME=]PATH", help="default build/%s; repeat it to compare" % exe)
    ap.add_argument("--workload", action="append", choices=("hello", "json_fmt", "scale", "bundle"))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--opt", choices=("O0", "O1", "O2"), default="O1")
    ap.add_argument("--units", type=int, default=SCALE_UNITS, help="size of the 1x scale program (default %d)" % SCALE_UNITS)
    ap.add_argument("--bundle", help="the bundle to compile; also selects the workload `bundle`")
    ap.add_argument("--std-root", default=os.path.join(ROOT, "std"))
    ap.add_argument("--min-free-mb", type=int, default=2500, help="wait before each run until this much memory is free (default 2500)")
    ap.add_argument("--json-out")
    o = ap.parse_args(argv)
    if o.runs < 1 or o.units < 1:
        ap.error("--runs and --units must be at least 1")
    compilers = []
    for c in o.compiler or [os.path.join(ROOT, "build", exe)]:
        name, sep, path = c.partition("=")
        if not sep:
            name, path = "c%d" % (len(compilers) + 1), c
        if not os.path.isfile(path):
            ap.error("no compiler at %s" % path)
        if name in [n for n, _ in compilers]:
            ap.error("two compilers are named %s" % name)
        compilers.append((name, os.path.abspath(path)))
    wids = o.workload or (["bundle"] if o.bundle else ["hello", "json_fmt", "scale"])
    if o.bundle and "bundle" not in wids:
        wids.append("bundle")
    rows, bad = [], False
    with tempfile.TemporaryDirectory(prefix="compile_speed_") as tmp:
        jobs = []
        for w in wids:
            if w == "json_fmt":
                jobs.append((w, os.path.join(ROOT, "examples", "json_fmt", "main.ax")))
            elif w == "bundle":
                b = o.bundle or find_bundle(compilers[0][1])
                if not b or not os.path.isfile(b):
                    ap.error("no axiomc_bundle.ax next to the compiler: give --bundle FILE")
                jobs.append((w, os.path.abspath(b)))
            else:
                for f in ((1,) if w == "hello" else (1, 2, 4)):
                    p = os.path.join(tmp, "%s_%d.ax" % (w, f))
                    with open(p, "w", encoding="utf-8", newline="\n") as fh:
                        fh.write("fn main() -> i32 { return 42 }\n" if w == "hello" else scale_program(o.units * f))
                    jobs.append((w if w == "hello" else "scale_%dx" % f, p))
        for wid, src in jobs:
            res = measure(compilers, wid, src, o.opt, o.runs, tmp, os.path.abspath(o.std_root), o.min_free_mb)
            shas = set().union(*[d["sha"] for d in res.values()])
            if len(shas) != 1:
                bad = True
                print("OUTPUT DIFFERS: %s: %s" % (wid, {n: sorted(s[:16] for s in d["sha"]) for n, d in res.items()}))
            for n, d in res.items():
                rows.append(dict(d, workload=wid, compiler=n, opt=o.opt, bytes=os.path.getsize(src), sha=sorted(d["sha"])))
    print_table(rows)
    for n, _ in compilers:
        by = {r["workload"]: r for r in rows if r["compiler"] == n}
        if "scale_1x" in by:
            print("\ngrowth of %s (1.0 = linear, 2.0 = quadratic)" % n)
            print("%-10s %9s %9s %9s %8s %8s" % ("stage", "1x", "2x", "4x", "1x->2x", "2x->4x"))
            for s in ("cpu",) + STAGES:
                t = [min(by["scale_%dx" % f]["cpu"]) if s == "cpu" else by["scale_%dx" % f]["stages"].get(s, 0.0) for f in (1, 2, 4)]
                g = ["-" if x is None else "%.2f" % x for x in (growth(t[0], t[1]), growth(t[1], t[2]))]
                print("%-10s %8.3fs %8.3fs %8.3fs %8s %8s" % (s, t[0], t[1], t[2], g[0], g[1]))
    if o.json_out:
        with open(o.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(rows, f, indent=1, sort_keys=True)
            f.write("\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
