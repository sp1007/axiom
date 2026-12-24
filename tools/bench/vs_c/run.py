#!/usr/bin/env python3
"""Compare small Axiom programs with the same programs in C.

    python tools/bench/vs_c/run.py --axiomc build/axiomc2.exe [--std-root std] [--runs 5] [--only fib_calls,matrix]

Every `NAME.ax` here has a `NAME.c` that does the same work. The script builds both (axiomc -O0, -O1, -O2; gcc -O1, -O2),
checks that all of them print the same result (a difference makes the command fail), runs them alternately, one at a
time, and prints the CPU time per round: the minimum, the spread of the runs and the ratio to gcc.

The work is `ROUNDS` repetitions. The C program takes the number of rounds as its first argument, so it can be run long
enough to be measured; for Axiom the script changes the constant in a copy. The results are compared at the same number
of rounds. Times are divided by the rounds.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = ".exe" if os.name == "nt" else ""
ROUNDS_RE = re.compile(r"^const ROUNDS: i64 = (\d+)$", re.M)
AX = ["O0", "O1", "O2"]
CC = ["O1", "O2"]

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4

    def _cpu(proc):
        t = [wintypes.FILETIME() for _ in range(4)]
        if not _k32.GetProcessTimes(int(proc._handle), *[ctypes.byref(x) for x in t]):
            raise OSError(ctypes.get_last_error(), "GetProcessTimes")
        return sum((x.dwHighDateTime << 32 | x.dwLowDateTime) for x in t[2:]) / 1e7
else:
    import resource


def run(cmd, timeout):
    """(cpu seconds, stdout, exit code)"""
    if os.name != "nt":
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        out = p.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise
    if os.name == "nt":
        cpu = _cpu(p)
    else:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    return cpu, out.decode("utf-8", "replace"), p.returncode


def build(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        sys.exit("build failed: %s\n%s" % (" ".join(cmd), p.stdout.decode("utf-8", "replace")))


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--axiomc", required=True)
    ap.add_argument("--std-root")
    ap.add_argument("--gcc", default="gcc")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--only", help="comma-separated names")
    ap.add_argument("--min-time", type=float, default=0.3, help="Axiom -O1 and C run at least this many CPU seconds")
    ap.add_argument("--timeout", type=float, default=300)
    ap.add_argument("--work", help="folder for the executables (default: a temporary one)")
    ap.add_argument("--json", help="write all times to this file")
    a = ap.parse_args()

    names = sorted(f[:-3] for f in os.listdir(HERE) if f.endswith(".ax"))
    if a.only:
        want = a.only.split(",")
        unknown = [n for n in want if n not in names]
        if unknown:
            sys.exit("unknown program: %s" % ", ".join(unknown))
        names = want

    tmp = None
    if a.work:
        os.makedirs(a.work, exist_ok=True)
        work = a.work
    else:
        tmp = tempfile.TemporaryDirectory()
        work = tmp.name

    axiomc = os.path.abspath(a.axiomc)
    results, bad = {}, []
    head = "%-14s" % "ns per round" + "".join("%12s" % ("ax -" + o) for o in AX) + "".join("%12s" % ("gcc -" + o) for o in CC)
    print(head + "   O1/gccO1  O1/gccO2  spread")
    for n in names:
        with open(os.path.join(HERE, n + ".ax"), encoding="utf-8") as f:
            text = f.read()
        m = ROUNDS_RE.search(text)
        if not m:
            sys.exit("%s.ax: no `const ROUNDS: i64 = N`" % n)
        rounds = int(m.group(1))
        src = os.path.join(work, n + ".ax")

        def build_ax(o):
            exe = os.path.join(work, "%s_ax_%s%s" % (n, o, EXE))
            with open(src, "w", encoding="utf-8", newline="\n") as f:
                f.write(ROUNDS_RE.sub("const ROUNDS: i64 = %d" % rounds, text))
            build([axiomc, "build", src, "-o", exe, "-" + o] + (["--std-root", a.std_root] if a.std_root else []))
            return [exe]

        # The clock of the process times ticks every 16 ms on Windows: repeat until -O1 runs long enough.
        while run(build_ax("O1"), a.timeout)[0] < a.min_time:
            rounds *= 2
        prog = {"ax " + o: build_ax(o) for o in AX}
        for o in CC:
            exe = os.path.join(work, "%s_c_%s%s" % (n, o, EXE))
            build([a.gcc, "-" + o, "-std=gnu11", os.path.join(HERE, n + ".c"), "-o", exe])
            prog["gcc " + o] = [exe]

        same = sha(prog["ax O1"][0]) == sha(prog["ax O2"][0])
        ref = None
        for k, cmd in prog.items():
            _, out, code = run(cmd + ([str(rounds)] if k.startswith("gcc") else []), a.timeout)
            if ref is None:
                ref = (out, code)
            if (out, code) != ref or code != 0 or not out:
                bad.append("%s: %s printed %r with exit code %d; %s printed %r with %d"
                           % (n, k, out, code, next(iter(prog)), ref[0], ref[1]))
        if any(b.startswith(n + ":") for b in bad):
            print("%-14s WRONG RESULT" % n)
            continue

        reps = {k: rounds for k in prog}
        for k in prog:
            if k.startswith("gcc"):
                while run(prog[k] + [str(reps[k])], a.timeout)[0] < a.min_time:
                    reps[k] *= 2
        if same:
            del prog["ax O2"]
        times = {k: [] for k in prog}
        for i in range(a.runs):
            for k in (list(prog) if i % 2 == 0 else list(prog)[::-1]):
                cpu = run(prog[k] + ([str(reps[k])] if k.startswith("gcc") else []), a.timeout)[0]
                times[k].append(cpu / reps[k] * 1e9)
        best = {k: min(v) for k, v in times.items()}
        spread = max((max(v) - min(v)) / min(v) for v in times.values() if min(v) > 0)
        cells = []
        for k in ["ax " + o for o in AX] + ["gcc " + o for o in CC]:
            cells.append("%12s" % ("= O1" if k == "ax O2" and same else "%.1f" % best[k]))
        print("%-14s%s   %8.1f  %8.1f  %5.0f %%" % (n, "".join(cells), best["ax O1"] / best["gcc O1"],
                                                   best["ax O1"] / best["gcc O2"], spread * 100), flush=True)
        results[n] = {"rounds": reps, "ns_per_round": times, "o1_is_o2": same}
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=1)
    if tmp:
        tmp.cleanup()
    if bad:
        print("\nWRONG RESULTS\n" + "\n".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
