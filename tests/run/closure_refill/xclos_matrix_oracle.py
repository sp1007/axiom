#!/usr/bin/env python3
"""T558y matrix oracle: closures refilling members of one variable.

Generates every combination of 2 and 3 closures over one variable `h`, each
closure refilling a non-empty subset of the members a, b, c (1 to 3 members),
with a panic at each refill in turn and with no panic at all; the same matrix
with `Vec` members. Expected output comes from the hand model below, written
from the refill semantics, not from the compiler:

- `step(r, at)` drops its argument (printing `d<x> `) and returns `x + 1`, or
  panics when `x == at`, in which case the argument drops on unwind.
- A member whose refill panicked is empty; on unwind the live members of `h`
  drop in declaration order. With no panic all members drop at the end.
- `sv(v, at, val)` pushes `R { x: val }` or panics when `v.len == at`; the
  argument vector drops on unwind, printing `d<val> ` per element, and the
  other live members drop in declaration order.

Nested scenarios (T558z) add one outer closure refilling a subset of the
members around an inner closure refilling another subset, panic at each
refill in turn and with no panic; the model sequence is the outer refills
followed by the inner refills.

Scenarios are batched into generated programs; each scenario runs in a scoped
thread so a panic is caught and the batch continues. Each scenario prints its
drops, then `1| ` when it panicked and `0| ` when it did not.

The interpreter leg always runs. Native -O0/-O1 legs run when the compiler
accepts `--panic unwind` for native code on this host; where it does not
(x86_64-linux today) they are reported as skipped, not passed.
"""
import itertools
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MEMBERS = ("a", "b", "c")
INIT = {"a": 1, "b": 20, "c": 40}
VAL = {"a": 5, "b": 6, "c": 7}
BATCH = 100

HEADER_R = """use std.core.panics.panic
use std.thread.scope
use std.thread.Scope
use std.core.result.Result
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); } }
fn step(r: R, at: i32) -> R { if r.x == at { panic("boom"); }; R { x: r.x + 1 } }
struct H { a: R, b: R, c: R }
"""

HEADER_V = """use std.core.panics.panic
use std.thread.scope
use std.thread.Scope
use std.core.result.Result
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); } }
use std.alloc.vec.Vec
use std.alloc.vec.vec_new
use std.alloc.vec.vec_push
fn sv(mut v: Vec<R>, at: usize, val: i32) -> Vec<R> { if v.len == at { panic("boom"); }; vec_push(mut_view(v), R { x: val }); v }
struct H { a: Vec<R>, b: Vec<R>, c: Vec<R> }
"""


def subsets():
    out = []
    for size in (1, 2, 3):
        out.extend(itertools.combinations(MEMBERS, size))
    return out


def scenarios():
    """(kind, closures, panic_at) with panic_at -1 for no panic."""
    subs = subsets()
    for kind in ("r", "v"):
        for nclos in (2, 3):
            for closures in itertools.product(subs, repeat=nclos):
                total = sum(len(c) for c in closures)
                for panic_at in range(-1, total):
                    yield kind, closures, panic_at


def nested_scenarios():
    """(kind, outer, inner, panic_at): one outer closure around one inner."""
    subs = [()] + subsets()
    for kind in ("r", "v"):
        for outer in subs:
            for inner in subs:
                if not outer and not inner:
                    continue
                total = len(outer) + len(inner)
                for panic_at in range(-1, total):
                    yield kind, outer, inner, panic_at


def model(kind, closures, panic_at):
    """Hand model: (expected stdout of the scenario, panicked)."""
    out = []
    if kind == "r":
        state = dict(INIT)
        live = set(MEMBERS)
        idx = 0
        for clos in closures:
            for m in clos:
                out.append("d%d " % state[m])
                if idx == panic_at:
                    live.discard(m)
                    for other in MEMBERS:
                        if other in live:
                            out.append("d%d " % state[other])
                    return "".join(out), True
                state[m] += 1
                idx += 1
        for m in MEMBERS:
            out.append("d%d " % state[m])
        return "".join(out), False
    lens = {m: 0 for m in MEMBERS}
    live = set(MEMBERS)
    idx = 0
    for clos in closures:
        for m in clos:
            if idx == panic_at:
                out.append(("d%d " % VAL[m]) * lens[m])
                live.discard(m)
                for other in MEMBERS:
                    if other in live:
                        out.append(("d%d " % VAL[other]) * lens[other])
                return "".join(out), True
            lens[m] += 1
            idx += 1
    for m in MEMBERS:
        out.append(("d%d " % VAL[m]) * lens[m])
    return "".join(out), False


def scenario_src(kind, closures, panic_at, name):
    lines = []
    if kind == "r":
        lines.append(
            "fn %s() { let mut h = H { a: R { x: 1 }, b: R { x: 20 }, c: R { x: 40 } }\n" % name
        )
        state = dict(INIT)
        idx = 0
        for ci, clos in enumerate(closures):
            body = []
            for m in clos:
                at = state[m] if idx == panic_at else 99
                body.append("h.%s = step(h.%s, %d);" % (m, m, at))
                state[m] += 1
                idx += 1
            lines.append(
                " { let mut c%d = || -> i32 { %s 0 }; c%d(); }" % (ci, " ".join(body), ci)
            )
    else:
        lines.append(
            "fn %s() { let mut h = H { a: vec_new<R>(), b: vec_new<R>(), c: vec_new<R>() }\n"
            % name
        )
        lens = {m: 0 for m in MEMBERS}
        idx = 0
        for ci, clos in enumerate(closures):
            body = []
            for m in clos:
                at = lens[m] if idx == panic_at else 99
                body.append("h.%s = sv(h.%s, %d, %d);" % (m, m, at, VAL[m]))
                lens[m] += 1
                idx += 1
            lines.append(
                " { let mut c%d = || -> i32 { %s 0 }; c%d(); }" % (ci, " ".join(body), ci)
            )
    lines.append(" }")
    return "\n".join(lines)


def scenario_src_nested(kind, outer, inner, panic_at, name):
    # Refill order is the outer members, then the inner members; `at` marks the
    # panicking refill by its position in that sequence.
    seq = list(outer) + list(inner)
    if kind == "r":
        state = dict(INIT)
        ats = []
        for idx, m in enumerate(seq):
            ats.append(state[m] if idx == panic_at else 99)
            state[m] += 1
        outer_body = " ".join(
            "h.%s = step(h.%s, %d);" % (m, m, ats[i]) for i, m in enumerate(outer)
        )
        inner_body = " ".join(
            "h.%s = step(h.%s, %d);" % (m, m, ats[len(outer) + i])
            for i, m in enumerate(inner)
        )
        return (
            "fn %s() { let mut h = H { a: R { x: 1 }, b: R { x: 20 }, c: R { x: 40 } }\n"
            " { let mut f = || -> i32 { %s"
            " { let mut i = || -> i32 { %s 0 }\n i(); }\n 0 }; f(); } }"
            % (name, outer_body, inner_body)
        )
    lens = {m: 0 for m in MEMBERS}
    ats = []
    for idx, m in enumerate(seq):
        ats.append(lens[m] if idx == panic_at else 99)
        lens[m] += 1
    outer_body = " ".join(
        "h.%s = sv(h.%s, %d, %d);" % (m, m, ats[i], VAL[m])
        for i, m in enumerate(outer)
    )
    inner_body = " ".join(
        "h.%s = sv(h.%s, %d, %d);" % (m, m, ats[len(outer) + i], VAL[m])
        for i, m in enumerate(inner)
    )
    return (
        "fn %s() { let mut h = H { a: vec_new<R>(), b: vec_new<R>(), c: vec_new<R>() }\n"
        " { let mut f = || -> i32 { %s"
        " { let mut i = || -> i32 { %s 0 }\n i(); }\n 0 }; f(); } }"
        % (name, outer_body, inner_body)
    )


def batch_src(kind, batch):
    parts = [HEADER_R if kind == "r" else HEADER_V]
    for i, (closures, panic_at) in enumerate(batch):
        parts.append(scenario_src(kind, closures, panic_at, "s%d" % i))
    parts.append("fn main() -> i32 {")
    for i in range(len(batch)):
        parts.append(
            " { let r: i32 = scope(|s: view<Scope>| -> i32 {"
            " let j = s.spawn(|| -> i32 { s%d(); 0 });"
            " match j.join() { Result.Ok(v) => 0, Result.Err(e) => 1 } });"
            ' print_int(r as i64); print("| "); }' % i
        )
    parts.append(" 0 }")
    return "\n".join(parts) + "\n"


def batch_src_nested(kind, batch):
    parts = [HEADER_R if kind == "r" else HEADER_V]
    for i, (outer, inner, panic_at) in enumerate(batch):
        parts.append(scenario_src_nested(kind, outer, inner, panic_at, "s%d" % i))
    parts.append("fn main() -> i32 {")
    for i in range(len(batch)):
        parts.append(
            " { let r: i32 = scope(|s: view<Scope>| -> i32 {"
            " let j = s.spawn(|| -> i32 { s%d(); 0 });"
            " match j.join() { Result.Ok(v) => 0, Result.Err(e) => 1 } });"
            ' print_int(r as i64); print("| "); }' % i
        )
    parts.append(" 0 }")
    return "\n".join(parts) + "\n"


def batch_expected(kind, batch):
    out = []
    for closures, panic_at in batch:
        text, panicked = model(kind, closures, panic_at)
        out.append(text + ("1| " if panicked else "0| "))
    return "".join(out)


def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def main(argv):
    compiler, tmp = argv[1], Path(argv[3])
    tmp.mkdir(parents=True, exist_ok=True)
    by_kind = {"r": [], "v": []}
    for kind, closures, panic_at in scenarios():
        by_kind[kind].append((closures, panic_at))
    total = sum(len(v) for v in by_kind.values())
    jobs = []  # (label, source path, expected stdout)
    for kind in ("r", "v"):
        items = by_kind[kind]
        for start in range(0, len(items), BATCH):
            batch = items[start:start + BATCH]
            label = "%s-%d" % (kind, start // BATCH)
            src = tmp / ("matrix_%s.ax" % label)
            src.write_text(batch_src(kind, batch))
            jobs.append((label, src, batch_expected(kind, batch)))
    nested_by_kind = {"r": [], "v": []}
    for kind, outer, inner, panic_at in nested_scenarios():
        nested_by_kind[kind].append((outer, inner, panic_at))
    total += sum(len(v) for v in nested_by_kind.values())
    for kind in ("r", "v"):
        items = nested_by_kind[kind]
        for start in range(0, len(items), BATCH):
            batch = items[start:start + BATCH]
            label = "nest-%s-%d" % (kind, start // BATCH)
            src = tmp / ("matrix_%s.ax" % label)
            src.write_text(batch_src_nested(kind, batch))
            expected = batch_expected(
                kind, [([outer, inner], panic_at) for outer, inner, panic_at in batch]
            )
            jobs.append((label, src, expected))

    failures = []

    def check_interp(job):
        label, src, expected = job
        r = run([compiler, "run", "--interp", "--panic", "unwind", str(src)])
        if r.returncode != 0 or r.stdout != expected:
            return (label, "interp rc=%d stdout=%r expected=%r stderr=%s"
                    % (r.returncode, r.stdout[:400], expected[:400], r.stderr[:400]))
        return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        for bad in pool.map(check_interp, jobs):
            if bad:
                failures.append(bad)
    if failures:
        for label, msg in failures[:5]:
            print("MATRIX-FAIL %s %s" % (label, msg))
        return 1

    # Native legs where this host supports --panic unwind natively.
    native = "skipped-unwind-unsupported"
    probe_src = tmp / "probe.ax"
    probe_src.write_text("fn main() -> i32 { 0 }\n")
    exe = tmp / "matrix_probe"
    probe = run([compiler, "build", "--panic", "unwind", "-o", str(exe), str(probe_src)])
    if probe.returncode == 0 and exe.exists():
        native = "ran"
        for opt in ("-O0", "-O1"):
            def check_native(job, opt=opt):
                label, src, expected = job
                exe = tmp / ("matrix_%s_%s" % (label, opt[1:]))
                b = run([compiler, "build", "--panic", "unwind", opt,
                         "-o", str(exe), str(src)])
                if b.returncode != 0:
                    return (label, "%s build rc=%d stderr=%s"
                            % (opt, b.returncode, b.stderr[:400]))
                r = run([str(exe)])
                if r.returncode != 0 or r.stdout != expected:
                    return (label, "%s rc=%d stdout=%r expected=%r stderr=%s"
                            % (opt, r.returncode, r.stdout[:400],
                               expected[:400], r.stderr[:400]))
                return None
            with ThreadPoolExecutor(max_workers=2) as pool:
                for bad in pool.map(check_native, jobs):
                    if bad:
                        failures.append(bad)
        if failures:
            for label, msg in failures[:5]:
                print("MATRIX-FAIL %s %s" % (label, msg))
            return 1
    print("MATRIX-OK scenarios=%d batches=%d interp=ok native=%s"
          % (total, len(jobs), native))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
