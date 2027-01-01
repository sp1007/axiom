#!/usr/bin/env python3
"""T563d: exact text of the generator borrow errors, and no empty text for
any diagnostic code the generator checker can emit (plus the other AX_GEN_*
codes, which go through typeck)."""
import json
import os
import subprocess
import sys

compiler, _build, tmp, root = sys.argv[1:5]
std_root = os.path.join(root, "std")

CASES = {
    # (source, {code: exact message})
    "closure": ("""
module m
gen fn bad() -> Yield<i32> {
    let mut n: i32 = 10
    let mut c = || -> i32 { n = n + 1; n }
    yield c()
    yield c()
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_SELF_BORROW_ACROSS_YIELD":
      "`c` borrows generator local `n` and is held across `yield`; "
      "make it again after the `yield`, or change `n` directly"}),
    "view": ("""
module m
gen fn bad() -> Yield<i32> {
    let x = 42
    let v: view<i32> = view(x)
    yield 1
    yield *v
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_SELF_BORROW_ACROSS_YIELD":
      "`v` borrows generator local `x` and is held across `yield`; "
      "make it again after the `yield`, or change `x` directly"}),
    "struct_holding_closure": ("""
module m
struct Holder<F> { f: F }
gen fn bad() -> Yield<i32> {
    let mut n: i32 = 10
    let mut h = Holder { f: || -> i32 { n = n + 1; n } }
    yield (h.f)()
    yield (h.f)()
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_SELF_BORROW_ACROSS_YIELD":
      "`h` borrows generator local `n` and is held across `yield`; "
      "make it again after the `yield`, or change `n` directly"}),
    "tls_view": ("""
module m
@thread_local
static TLS_VAL: i32 = 123
gen fn bad() -> Yield<i32> {
    let tv: view<i32> = view(TLS_VAL)
    yield 1
    yield *tv
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_VIEW_ACROSS_YIELD":
      "`tv` borrows `TLS_VAL` and is held across `yield`; "
      "make the view again after the `yield`, or copy the value before the `yield`"}),
    "yielded_view": ("""
module m
gen fn bad() -> Yield<view<i32>> {
    let local_val = 99
    yield view(local_val)
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_VIEW_ACROSS_YIELD":
      "the yielded value borrows `local_val`; "
      "yield an owned copy instead of a view into a generator local"}),
    "yield_outside": ("""
module m
fn bad() -> i32 {
    yield 1
    return 0
}
fn main() -> i32 { return bad(); }
""", {"AX_GEN_YIELD_OUTSIDE_GEN": None}),
    "return_value": ("""
module m
gen fn bad() -> Yield<i32> {
    yield 1
    return 2
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_RETURN_VALUE": None}),
    "recursive": ("""
module m
gen fn bad(n: i32) -> Yield<i32> {
    yield n
    if n > 0 {
        let _sub = bad(n - 1)
    }
}
fn main() -> i32 { let _g = bad(3); return 0; }
""", {"AX_GEN_RECURSIVE": None}),
    "gpu": ("""
module m
@gpu
gen fn bad() -> Yield<i32> {
    yield 1
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_GEN_GPU_FORBIDDEN": None}),
    "move_after_move": ("""
module m
struct Boxed { val: i32 }
gen fn bad() -> Yield<Boxed> {
    let b = Boxed { val: 10 }
    yield b
    yield b
}
fn main() -> i32 { let _g = bad(); return 0; }
""", {"AX_MOVE_USE_AFTER_MOVE": "`b` is used after it was moved"}),
}

failures = []
for name, (src, want) in CASES.items():
    path = os.path.join(tmp, name + ".ax")
    with open(path, "w") as f:
        f.write(src)
    r = subprocess.run([compiler, "check", "--json", "--std-root", std_root, path],
                       capture_output=True, text=True, timeout=120)
    try:
        doc = json.loads(r.stderr[r.stderr.index("{"):])
    except Exception:
        failures.append(f"{name}: no JSON diagnostics: {r.stderr[:300]}")
        continue
    diags = doc.get("diagnostics", [])
    for d in diags:
        if not (d.get("message") or "").strip():
            failures.append(f"{name}: {d.get('code')} has an empty message")
    for code, exact in want.items():
        got = [d.get("message") for d in diags if d.get("code") == code]
        if not got:
            failures.append(f"{name}: no {code} in {[d.get('code') for d in diags]}")
        elif exact is not None and exact not in got:
            failures.append(f"{name}: {code} message {got!r} != {exact!r}")

if failures:
    print("GEN-DIAG-TEXT FAIL")
    for f in failures:
        print(" ", f)
    sys.exit(1)
print("GEN-DIAG-TEXT-OK")
