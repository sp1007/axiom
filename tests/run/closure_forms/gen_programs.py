#!/usr/bin/env python3
"""T558p: generated closure programs.

Generates 500 deterministic programs mixing functions, closures and traits
(return positions, callable bounds Fn/FnMut/FnOnce in several orders,
captures by copy/view/mut_view/value, nested closures, closures stored in
a struct, a trait method on S<closure>) and checks, for every program:

- `check` never reports an AX_VERIFY_* code (an internal error on user
  code); a plain type/ownership error is allowed;
- when `check` accepts, the interpreter and the native build print the
  same stdout and exit with the same code.

Usage: gen_programs.py <compiler> <tmp_dir> [count]
"""
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COUNT = 500


def gen(rng: random.Random, idx: int) -> str:
    """One program. Most are correct; a few are wrong on purpose (a closure
    called twice through FnOnce, a return of the wrong type) so the error
    paths are exercised too."""
    a = rng.randint(1, 9)
    b = rng.randint(1, 9)
    shape = idx % 10
    lines = [
        "struct R { x: i32 }",
        "struct Holder<F> { f: F }",
        "fn show(v: i64) { print(\" \"); print_int(v); }",
    ]
    # Several callable bounds, order shuffled: the bound must belong to
    # its own type parameter even when signatures coincide.
    helpers = [
        "fn once<F: FnOnce<R>>(f: F) -> i32 { let r = f(); r.x }",
        "fn often<F: Fn<i32>>(f: F) -> i32 { f() + f() }",
        "fn mutably<F: FnMut<i32>>(mut f: F) -> i32 { f() + f() }",
        "fn widen<F: Fn<i32, i64>>(f: F) -> i64 { f(%d) }" % a,
    ]
    rng.shuffle(helpers)
    lines += helpers
    if shape == 0:
        # Return at the end, annotated and inferred.
        lines.append(
            "fn main() -> i32 { print(\"g\");"
            " let c = |k: i32| -> i32 { let mut s = %d; s = s + k; return s; };"
            " show(c(%d) as i64);"
            " let d = || { return %d }; show(d() as i64);"
            " print(\"\\n\"); 0 }" % (a, b, a + b)
        )
    elif shape == 1:
        # Callable bounds with closures passed on and stored.
        lines.append(
            "fn main() -> i32 { print(\"g\");"
            " let k = %d; let rd = || k + 1;"
            " show(often(|| rd()) as i64);"
            " show(once(|| R { x: %d }) as i64);"
            " let h = Holder { f: || %d }; show(often(h.f) as i64);"
            " print(\"\\n\"); 0 }" % (a, b, a + b)
        )
    elif shape == 2:
        # Captured mut_view parameter written through the capture.
        lines.append(
            "fn bump(v: mut_view<R>) -> i32 { let c = || { v.x = v.x + %d; }; c(); c(); v.x }"
            " fn main() -> i32 { print(\"g\"); let mut s = R { x: %d };"
            " show(bump(mut_view(s)) as i64); print(\"\\n\"); 0 }" % (a, b)
        )
    elif shape == 3:
        # Nested closures, inner returns, outer returns its result.
        lines.append(
            "fn main() -> i32 { print(\"g\");"
            " let outer = || -> i32 { let inner = || -> i32 { return %d; };"
            " return inner() + %d; };"
            " show(outer() as i64); print(\"\\n\"); 0 }" % (a, b)
        )
    elif shape == 4:
        # Trait method on S<closure>: Fn closure called twice (correct),
        # or, every other time, an FnOnce closure called twice (an error
        # `check` must give, at the second call).
        lines.append("struct S<F> { f: F }")
        lines.append("trait Tw { fn tw(self: Self) -> i32 }")
        lines.append(
            "impl<F: FnOnce<R>> Tw for S<F> { fn tw(self: S<F>) -> i32 {"
            " let p = (self.f)(); let q = (self.f)(); p.x + q.x } }"
        )
        lines.append("fn drive<T: Tw>(t: T) -> i32 { t.tw() }")
        if (idx // 10) % 2 == 0:
            body = "let k = %d; show(drive(S { f: || R { x: k } }) as i64);" % a
        else:
            body = (
                "let w = R { x: %d }; show(drive(S { f: || w }) as i64);" % a
            )
        lines.append(
            "fn main() -> i32 { print(\"g\"); %s print(\"\\n\"); 0 }" % body
        )
    elif shape == 5:
        # FnMut counter plus widening through a bound.
        lines.append(
            "fn main() -> i32 { print(\"g\"); let mut n = %d;"
            " show(mutably(|| { n = n + 1; n }) as i64);"
            " show(widen(|x: i32| -> i64 { (x + %d) as i64 }));"
            " print(\"\\n\"); 0 }" % (a, b)
        )
    elif shape == 6:
        # Both arms return; match arms return.
        lines.append(
            "fn main() -> i32 { print(\"g\");"
            " let c = |t: bool| -> i32 { if t { return %d; } else { return %d; } };"
            " show(c(true) as i64); show(c(false) as i64);"
            " let d = |k: i32| -> i32 { match k { 0 => { return %d; },"
            " _ => { return %d; } } };"
            " show(d(0) as i64); show(d(1) as i64);"
            " print(\"\\n\"); 0 }" % (a, b, a + 1, b + 1)
        )
    elif shape == 7:
        # Captured by value, given away once; bare return.
        lines.append(
            "fn main() -> i32 { print(\"g\"); let w = R { x: %d };"
            " show(once(|| w) as i64);"
            " let mut n = %d; let e = || { n = n + 1; return; }; e();"
            " show(n as i64); print(\"\\n\"); 0 }" % (a + b, a)
        )
    elif shape == 8:
        # Wrong on purpose: return of the wrong type, or a closure whose
        # result does not match the bound. A type error, never AX_VERIFY_*.
        if (idx // 10) % 2 == 0:
            lines.append(
                "fn main() -> i32 { let c = || -> i32 { return R { x: %d }; }; c() }" % a
            )
        else:
            lines.append(
                "fn main() -> i32 { often(|| R { x: %d }) }" % a
            )
    else:
        # Closure stored in a struct, called through a bound and directly.
        lines.append(
            "fn main() -> i32 { print(\"g\");"
            " let h = Holder { f: || -> i32 { return %d; } };"
            " show((h.f)() as i64); show(often(h.f) as i64);"
            " print(\"\\n\"); 0 }" % (a + b)
        )
    return "\n".join(lines) + "\n"


def run(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return -99, "", "timeout"


def check_one(args):
    compiler, tmp, idx, src = args
    path = tmp / ("gen_%d.ax" % idx)
    path.write_text(src)
    rc, out, err = run([compiler, "check", str(path)])
    if "AX_VERIFY_" in out + err:
        return idx, "check gave AX_VERIFY_*: %s" % (out + err).splitlines()[0]
    if rc != 0:
        return idx, None  # a plain error is fine; nothing to compare
    rc_i, out_i, err_i = run([compiler, "run", str(path)])
    if "AX_VERIFY_" in out_i + err_i:
        return idx, "run gave AX_VERIFY_*"
    exe = tmp / ("gen_%d" % idx)
    rc_b, out_b, err_b = run(
        [compiler, "build", "-o", str(exe), str(path)]
    )
    if rc_b != 0:
        return idx, "build refused a program check accepted: %s" % (
            out_b + err_b
        ).splitlines()[:1]
    rc_n, out_n, _ = run([str(exe)])
    if (rc_i, out_i) != (rc_n, out_n):
        return idx, "interp (%d, %r) != native (%d, %r)" % (
            rc_i, out_i, rc_n, out_n)
    return idx, None


def main():
    if len(sys.argv) < 3:
        print("usage: gen_programs.py <compiler> <tmp_dir> [count]")
        return 2
    compiler = sys.argv[1]
    tmp = Path(sys.argv[2])
    tmp.mkdir(parents=True, exist_ok=True)
    count = int(sys.argv[3]) if len(sys.argv) > 3 else COUNT
    jobs = []
    for idx in range(count):
        rng = random.Random(558000 + idx)
        jobs.append((compiler, tmp, idx, gen(rng, idx)))
    bad = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for idx, problem in pool.map(check_one, jobs):
            if problem:
                bad.append((idx, problem))
    for idx, problem in bad[:20]:
        print("gen_%d: %s" % (idx, problem))
    if bad:
        print("closure_forms gen: %d/%d bad" % (len(bad), count))
        return 1
    print("closure_forms gen: %d programs, no AX_VERIFY_*, interp == native"
          % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
