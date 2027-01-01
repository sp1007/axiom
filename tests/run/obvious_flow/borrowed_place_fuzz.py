# T599r fuzzer: destructuring a borrowed place (field, view, closure capture)
# must behave as reading/moving the bound parts directly from that place.
# Usage: python3 borrowed_place_fuzz.py <axiomc> <first seed> <count> <work dir>
# Run from the repository root. Prints a counter and any DIFF/MODE defects.
import collections
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

H = """use std.core.panics.panic
use std.panic.catch_unwind
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" ") } }
struct W { a: R, b: R, c: i32 }
struct O { w: W, r: R }
fn mk(n: i32) -> O { O { w: W { a: R { x: n }, b: R { x: n + 1 }, c: n }, r: R { x: n + 2 } } }
fn eat(r: R) { print("e"); print_int(r.x as i64); print(" ") }
fn boom(b: bool) { if b { panic("x") } }
"""


def prog(seed):
    rng = random.Random(seed)
    ctx = rng.choice(["field", "view", "mut_view", "closure", "closure_move", "match_field", "if_let_view"])
    bind = rng.choice(["c", "a", "ab", "ac"])
    pan = rng.random() < 0.3
    eat_it = rng.random() < 0.5
    names = {"a": "va", "b": "vb", "c": "vc"}
    sel = list(bind)
    pat = "W { " + ", ".join(f"{k}: {names[k]}" for k in sel) + ", .. }"
    # In a view, a non-Copy part binds as view<R>; read it, never eat it.
    view_ctx = ctx in ("view", "mut_view", "if_let_view")
    uses = []
    for k in sel:
        if k == "c":
            uses.append('print_int(*vc as i64); print(" ")' if ctx == "mut_view" else 'print_int(vc as i64); print(" ")')
        elif view_ctx:
            uses.append(f'print_int({names[k]}.x as i64); print(" ")')
        elif eat_it:
            uses.append(f"eat({names[k]})")
        else:
            uses.append(f'print_int({names[k]}.x as i64); print(" ")')
    if pan:
        uses.append("boom(z == 1)")
    body = "\n".join(uses)
    direct_uses = []
    for k in sel:
        if k == "c":
            direct_uses.append('print_int(o.w.c as i64); print(" ")')
        elif view_ctx:
            direct_uses.append(f'print_int(o.w.{k}.x as i64); print(" ")')
        elif eat_it:
            direct_uses.append(f"eat(o.w.{k})")
        else:
            direct_uses.append(f'print_int(o.w.{k}.x as i64); print(" ")')
    if pan:
        direct_uses.append("boom(z == 1)")
    direct = "\n".join(direct_uses)
    if not view_ctx and ctx not in ("closure", "closure_move"):
        binds = "\n".join(f"let {names[k]} = o.w.{k}" for k in sel if k != "c")
        if binds:
            direct = binds + "\n" + "\n".join(
                u.replace("eat(o.w.a)", "eat(va)").replace("eat(o.w.b)", "eat(vb)")
                 .replace("o.w.a.x", "va.x").replace("o.w.b.x", "vb.x")
                for u in direct_uses)

    def wrap(inner, is_pat):
        if ctx == "field":
            src = f"let {pat} = o.w" if is_pat else ""
            return f"let mut o = mk(10)\n{src}\n{inner}"
        if ctx in ("view", "mut_view"):
            src = f"let {pat} = {ctx}(o.w)" if is_pat else ""
            return f"let mut o = mk(10)\n{src}\n{inner}"
        if ctx == "match_field":
            if is_pat:
                return f"let mut o = mk(10)\nmatch o.w {{ {pat} => {{\n{inner}\n}} }}"
            return f"let mut o = mk(10)\n{{\n{inner}\n}}"
        if ctx == "if_let_view":
            if is_pat:
                return f"let mut o = mk(10)\nif let {pat} = view(o.w) {{\n{inner}\n}}"
            return f"let mut o = mk(10)\n{{\n{inner}\n}}"
        # closure contexts: capture o.w through o
        if is_pat:
            return (f"let mut o = mk(10)\nlet f = |k: i32| -> i32 {{ let {pat} = o.w\n{inner}\nk }}\n"
                    f"print_int(f(0) as i64); print(\" \")")
        return (f"let mut o = mk(10)\nlet f = |k: i32| -> i32 {{\n{inner}\nk }}\n"
                f"print_int(f(0) as i64); print(\" \")")

    # Closure direct form reads o.w.* inside the closure: same capture mode
    # only when no part moves. For closure_move the pattern rest drops where
    # the holder rest dropped, so compare drop tokens as a multiset there.
    a = wrap(body, True)
    b = wrap(direct, False)
    tail = "".join(f"fn s{i}() -> i32 {{ s({i}) }}\n" for i in range(3))
    main = 'fn main() -> i32 { ' + "\n".join(
        f'let _ = catch_unwind<i32>(s{i}); print("| ")' for i in range(3)) + "; 0 }\n"
    wa = H + "fn s(z: i32) -> i32 {\n" + a + "\n0 }\n" + tail + main
    wb = H + "fn s(z: i32) -> i32 {\n" + b + "\n0 }\n" + tail + main
    return wa, wb, ctx + bind, pan


X = os.path.abspath(sys.argv[1])
D = sys.argv[4]
os.makedirs(D, exist_ok=True)


def run(src, name, mode):
    f = f"{D}/{name}.ax"
    with open(f, "w", newline="\n") as fh:
        fh.write(src)
    # Native x86_64-linux has no --panic unwind yet; interp covers unwind.
    fl = (["--panic", "unwind"] if mode == "i" else []) + ["--std-root", "std", f]
    try:
        if mode == "i":
            r = subprocess.run([X, "run"] + fl, capture_output=True, text=True, timeout=60)
        else:
            exe = f"{D}/{name}.exe"
            r = subprocess.run([X, "build", "-" + mode] + fl + ["-o", exe],
                               capture_output=True, text=True, timeout=60)
            if r.returncode:
                return "ERR " + r.stderr[:160]
            r = subprocess.run([os.path.abspath(exe)], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    if "error[" in r.stderr:
        return "ERR " + r.stderr[:160]
    return f"{r.returncode} {r.stdout}"


def norm(out, ctx):
    if ctx.startswith("closure") and any(k in ctx for k in "ab"):
        head, _, rest = out.partition(" ")
        return head + " " + " ".join(sorted(rest.split()))
    return out


def one(seed):
    a, b, ctx, pan = prog(seed)
    ra = run(a, f"{seed}a", "i")
    rb = run(b, f"{seed}b", "i")
    if ra.startswith("ERR") and rb.startswith("ERR"):
        return "ref"
    if norm(ra, ctx) != norm(rb, ctx):
        return f"DIFF {seed} {ctx}\n  {ra}\n  {rb}"
    if pan:
        return "ok"  # native Linux panic is abort; interp above covered unwind
    for mode in ("O0", "O1"):
        r = run(a, f"{seed}a", mode)
        if norm(r, ctx) != norm(ra, ctx):
            return f"MODE {mode} {seed} {ctx}\n  {ra}\n  {r}"
    return "ok"


seeds = range(int(sys.argv[2]), int(sys.argv[2]) + int(sys.argv[3]))
with ThreadPoolExecutor(2) as pool:
    results = list(pool.map(one, seeds))
print(collections.Counter(r.split()[0] for r in results))
bad = [r for r in results if r not in ("ok", "ref")]
print("\n".join(bad)[:5000])
sys.exit(1 if bad else 0)
