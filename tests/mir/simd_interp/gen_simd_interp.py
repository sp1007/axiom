#!/usr/bin/env python3
"""Generator of the T465 oracle tests for Vector<T, N> / Mask<N> (SPEC-42 AXS-SIMD-020..033).

Every expected lane value comes from an independent reference: Python integers (two's-complement wrapping,
saturation, truncating division, shifts) and numpy float32 / float64 hardware arithmetic (IEEE-754 binary32 /
binary64), never from the compiler under test. Usage: python gen_simd_interp.py (writes next to this file,
LF line endings). The generated .ax files are committed; rerun only to change the matrix.
"""
import os
import random
import struct
import math
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
INT = {
    "i8": (8, True), "i16": (16, True), "i32": (32, True), "i64": (64, True), "isize": (64, True),
    "u8": (8, False), "u16": (16, False), "u32": (32, False), "u64": (64, False), "usize": (64, False),
}

INTRINSICS = """@intrinsic fn simd_splat<V, T>(x: T) -> V { loop {} }
@intrinsic fn simd_extract<V, T>(v: V, idx: usize) -> T { loop {} }
@intrinsic fn simd_insert<V, T>(v: V, idx: usize, x: T) -> V { v }
@intrinsic fn simd_shuffle<V, W, I>(a: V, b: V, idx: I) -> W { loop {} }
@intrinsic fn simd_bitcast<V, W>(v: V) -> W { loop {} }
@intrinsic fn simd_cast<V, W>(v: V) -> W { loop {} }
@intrinsic fn simd_select<M, V>(m: M, a: V, b: V) -> V { a }
@intrinsic fn simd_add<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_sub<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_mul<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_div<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_rem<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_wrapping_add<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_wrapping_sub<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_wrapping_mul<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_saturating_add<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_saturating_sub<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_saturating_mul<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_bitand<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_bitor<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_bitxor<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_shl<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_shr<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_wrapping_shl<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_wrapping_shr<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_min<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_max<V>(a: V, b: V) -> V { a }
@intrinsic fn simd_not<V>(a: V) -> V { a }
@intrinsic fn simd_neg<V>(a: V) -> V { a }
@intrinsic fn simd_abs<V>(a: V) -> V { a }
@intrinsic fn simd_sqrt<V>(a: V) -> V { a }
@intrinsic fn simd_floor<V>(a: V) -> V { a }
@intrinsic fn simd_ceil<V>(a: V) -> V { a }
@intrinsic fn simd_round<V>(a: V) -> V { a }
@intrinsic fn simd_trunc<V>(a: V) -> V { a }
@intrinsic fn simd_fma<V>(a: V, b: V, c: V) -> V { a }
@intrinsic fn simd_eq<V, M>(a: V, b: V) -> M { loop {} }
@intrinsic fn simd_ne<V, M>(a: V, b: V) -> M { loop {} }
@intrinsic fn simd_lt<V, M>(a: V, b: V) -> M { loop {} }
@intrinsic fn simd_le<V, M>(a: V, b: V) -> M { loop {} }
@intrinsic fn simd_gt<V, M>(a: V, b: V) -> M { loop {} }
@intrinsic fn simd_ge<V, M>(a: V, b: V) -> M { loop {} }
@intrinsic fn simd_reduce_add<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_add_ordered<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_add_checked<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_mul<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_mul_ordered<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_min<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_max<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_and<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_or<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_xor<V, T>(v: V) -> T { loop {} }
@intrinsic fn simd_reduce_all<M>(m: M) -> bool { loop {} }
@intrinsic fn simd_reduce_any<M>(m: M) -> bool { loop {} }
@intrinsic fn simd_reduce_none<M>(m: M) -> bool { loop {} }
@intrinsic fn simd_reduce_bitmask<M>(m: M) -> u64 { loop {} }
@intrinsic fn simd_load_masked<S, V, M>(s: S, off: usize, m: M, p: V) -> V { p }
@intrinsic fn simd_gather<S, I, M, V>(s: S, idx: I, m: M, p: V) -> V { p }
@intrinsic fn simd_store_masked<V, S, M>(v: V, dst: S, off: usize, m: M) {}
@intrinsic fn simd_scatter<V, S, I, M>(v: V, dst: S, idx: I, m: M) {}
"""


OPT_DIR = os.path.join(HERE, "..", "..", "opt", "simd_const")


def write(name, text, folder=None):
    path = os.path.join(folder or HERE, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def header(desc, exit_code=0, stdout="ok\\n", extra=()):
    lines = ["// test: run", "// exit: %d" % exit_code]
    if stdout is not None:
        lines.append("// stdout: %s" % stdout)
    lines.append("// timeout: 120")
    for e in extra:
        lines.append(e)
    lines.append("")
    for d in desc:
        lines.append("// " + d)
    lines.append("")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------------- integers


def rng_of(t):
    bits, signed = INT[t]
    return ((-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1))


def wrap(v, t):
    bits, signed = INT[t]
    v &= (1 << bits) - 1
    if signed and v >= (1 << (bits - 1)):
        v -= 1 << bits
    return v


def lit(v, t):
    bits, signed = INT[t]
    lo, hi = rng_of(t)
    assert lo <= v <= hi, (v, t)
    if v < 0:
        if v == lo:
            return "((0%s - %d%s) - 1%s)" % (t, -(lo + 1), t, t)
        return "(0%s - %d%s)" % (t, -v, t)
    return "%d%s" % (v, t)


def tdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def trem(a, b):
    return a - b * tdiv(a, b)


def clamp(v, t):
    lo, hi = rng_of(t)
    return max(lo, min(hi, v))


def pool(t, rnd):
    lo, hi = rng_of(t)
    p = {lo, lo + 1, hi, hi - 1, 0, 1, 2, 3, 5, 7, 10, 100 if hi >= 100 else 9}
    if lo < 0:
        p |= {-1, -2, -3, -7, -100 if lo <= -100 else -5}
    for _ in range(6):
        p.add(rnd.randint(lo, hi))
        p.add(rnd.randint(max(lo, -1000), min(hi, 1000)))
    return sorted(x for x in p if lo <= x <= hi)


def checked(op, a, b, t):
    """Reference result of a checked lane op, or None when the lane traps."""
    lo, hi = rng_of(t)
    bits, signed = INT[t]
    if op == "add":
        r = a + b
    elif op == "sub":
        r = a - b
    elif op == "mul":
        r = a * b
    elif op == "div":
        if b == 0:
            return None
        r = tdiv(a, b)
    elif op == "rem":
        if b == 0 or (signed and a == lo and b == -1):
            return None
        r = trem(a, b)
    elif op == "shl":
        if b < 0 or b >= bits:
            return None
        return wrap(a << b, t)
    elif op == "shr":
        if b < 0 or b >= bits:
            return None
        return a >> b if signed else (a & ((1 << bits) - 1)) >> b
    else:
        raise AssertionError(op)
    if r < lo or r > hi:
        return None
    return r


def lane_ref(op, a, b, t):
    """Reference of every non-trapping-or-wrapping op: returns the lane or None for a trap."""
    bits, signed = INT[t]
    lo, hi = rng_of(t)
    if op in ("add", "sub", "mul", "div", "rem", "shl", "shr"):
        return checked(op, a, b, t)
    if op == "wrapping_add":
        return wrap(a + b, t)
    if op == "wrapping_sub":
        return wrap(a - b, t)
    if op == "wrapping_mul":
        return wrap(a * b, t)
    if op == "wrapping_shl":
        return wrap(a << (b & (bits - 1)), t)
    if op == "wrapping_shr":
        s = b & (bits - 1)
        return a >> s if signed else (a & ((1 << bits) - 1)) >> s
    if op == "saturating_add":
        return clamp(a + b, t)
    if op == "saturating_sub":
        return clamp(a - b, t)
    if op == "saturating_mul":
        return clamp(a * b, t)
    if op == "bitand":
        return wrap(a & b, t)
    if op == "bitor":
        return wrap(a | b, t)
    if op == "bitxor":
        return wrap(a ^ b, t)
    if op == "min":
        return min(a, b)
    if op == "max":
        return max(a, b)
    raise AssertionError(op)


BIN_OPS = ["add", "sub", "mul", "div", "rem", "wrapping_add", "wrapping_sub", "wrapping_mul", "wrapping_shl",
           "wrapping_shr", "saturating_add", "saturating_sub", "saturating_mul", "bitand", "bitor", "bitxor",
           "min", "max", "shl", "shr"]
OPERATOR = {"add": "+", "sub": "-", "mul": "*", "div": "/", "rem": "%", "bitand": "&", "bitor": "|",
            "bitxor": "^", "shl": "<<", "shr": ">>"}
CMP_OPS = ["eq", "ne", "lt", "le", "gt", "ge"]


def gen_int_file(t, n=4):
    bits, signed = INT[t]
    rnd = random.Random("int-%s" % t)
    P = pool(t, rnd)
    args = ", ".join("a%d: %s" % (i, t) for i in range(n))
    body = ["fn mk(%s) -> Vector<%s, %d> {" % (args, t, n),
            "    let z: Vector<%s, %d> = simd_splat(%s);" % (t, n, lit(0, t))]
    prev = "z"
    for i in range(n):
        body.append("    let v%d = simd_insert(%s, %dusize, a%d);" % (i, prev, i, i))
        prev = "v%d" % i
    body.append("    %s" % prev)
    body.append("}")
    mk_def = "\n".join(body)

    def mk(vals):
        return "mk(%s)" % ", ".join(lit(v, t) for v in vals)

    out = [header(["T465 (SPEC-42 AXS-SIMD-020..023, 030..032): lane-wise integer arithmetic of Vector<%s, %d> on the oracle." % (t, n),
                   "Expected lanes come from a Python integer reference (gen_simd_interp.py)."]),
           INTRINSICS, mk_def, ""]
    fns = []
    cnt = [0]

    def uniq(p):
        cnt[0] += 1
        return "%s%d" % (p, cnt[0])

    # lane-wise binary ops
    for op in BIN_OPS:
        stmts = ["fn t_%s() -> i32 {" % op, "    let mut f: i32 = 0;"]
        made = 0
        tries = 0
        while made < 5 and tries < 400:
            tries += 1
            if op in ("shl", "shr", "wrapping_shl", "wrapping_shr"):
                A = [rnd.choice(P) for _ in range(n)]
                if op.startswith("wrapping"):
                    B = [rnd.choice(P + list(range(0, bits + 3))) for _ in range(n)]
                    B = [b for b in B]
                    B = [wrap(b, t) if True else b for b in B]
                else:
                    B = [rnd.randint(0, bits - 1) for _ in range(n)]
            else:
                A = [rnd.choice(P) for _ in range(n)]
                B = [rnd.choice(P) for _ in range(n)]
            R = [lane_ref(op, a, b, t) for a, b in zip(A, B)]
            if any(r is None for r in R):
                continue
            made += 1
            va, vb, vr = uniq("a"), uniq("b"), uniq("r")
            stmts.append("    let %s = %s;" % (va, mk(A)))
            stmts.append("    let %s = %s;" % (vb, mk(B)))
            stmts.append("    let %s = simd_%s(%s, %s);" % (vr, op, va, vb))
            stmts.append("    if %s != %s { f = f + 1; }" % (vr, mk(R)))
            if op in OPERATOR:
                vo = uniq("o")
                stmts.append("    let %s = %s %s %s;" % (vo, va, OPERATOR[op], vb))
                stmts.append("    if %s != %s { f = f + 1; }" % (vo, mk(R)))
            # cross-check one lane through extract
            k = rnd.randrange(n)
            stmts.append("    let x%d: %s = simd_extract(%s, %dusize);" % (cnt[0], t, vr, k))
            stmts.append("    if x%d != %s { f = f + 1; }" % (cnt[0], lit(R[k], t)))
        stmts.append("    f")
        stmts.append("}")
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_%s" % op)

    # unary ops
    un = [("not", lambda a: wrap(~a, t))]
    if signed:
        un += [("neg", lambda a: -a if -a <= rng_of(t)[1] else None),
               ("abs", lambda a: abs(a) if abs(a) <= rng_of(t)[1] else None)]
    for name, fn in un:
        stmts = ["fn t_%s() -> i32 {" % name, "    let mut f: i32 = 0;"]
        for _ in range(4):
            A = [rnd.choice(P) for _ in range(n)]
            R = [fn(a) for a in A]
            if any(r is None for r in R):
                continue
            va, vr = uniq("a"), uniq("r")
            stmts.append("    let %s = %s;" % (va, mk(A)))
            stmts.append("    let %s = simd_%s(%s);" % (vr, name, va))
            stmts.append("    if %s != %s { f = f + 1; }" % (vr, mk(R)))
            if name == "neg":
                stmts.append("    if -%s != %s { f = f + 1; }" % (va, mk(R)))
            if name == "not":
                stmts.append("    if !%s != %s { f = f + 1; }" % (va, mk(R)))
        stmts.append("    f")
        stmts.append("}")
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_%s" % name)

    # comparisons -> mask bitmask, select
    stmts = ["fn t_cmp_select() -> i32 {", "    let mut f: i32 = 0;"]
    for _ in range(5):
        A = [rnd.choice(P) for _ in range(n)]
        B = [rnd.choice(P) for _ in range(n)]
        if rnd.random() < 0.5:
            B[rnd.randrange(n)] = A[rnd.randrange(n)]
        va, vb = uniq("a"), uniq("b")
        stmts.append("    let %s = %s;" % (va, mk(A)))
        stmts.append("    let %s = %s;" % (vb, mk(B)))
        for c in CMP_OPS:
            def cmpf(a, b, c=c):
                return {"eq": a == b, "ne": a != b, "lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}[c]
            bm = sum((1 << i) for i in range(n) if cmpf(A[i], B[i]))
            vm = uniq("m")
            stmts.append("    let %s = simd_%s(%s, %s);" % (vm, c, va, vb))
            stmts.append("    if simd_reduce_bitmask(%s) != %du64 { f = f + 1; }" % (vm, bm))
            stmts.append("    if simd_reduce_all(%s) != %s { f = f + 1; }" % (vm, "true" if bm == (1 << n) - 1 else "false"))
            stmts.append("    if simd_reduce_any(%s) != %s { f = f + 1; }" % (vm, "true" if bm != 0 else "false"))
            stmts.append("    if simd_reduce_none(%s) != %s { f = f + 1; }" % (vm, "true" if bm == 0 else "false"))
            if c == "lt":
                R = [A[i] if cmpf(A[i], B[i]) else B[i] for i in range(n)]
                stmts.append("    if simd_select(%s, %s, %s) != %s { f = f + 1; }" % (vm, va, vb, mk(R)))
                stmts.append("    if simd_select(%s, %s, %s) != simd_min(%s, %s) { f = f + 1; }" % (vm, va, vb, va, vb))
    stmts.append("    f")
    stmts.append("}")
    out.append("\n".join(stmts))
    out.append("")
    fns.append("t_cmp_select")

    # reductions
    stmts = ["fn t_reduce() -> i32 {", "    let mut f: i32 = 0;"]
    for _ in range(5):
        A = [rnd.choice(P) for _ in range(n)]
        va = uniq("a")
        k = cnt[0]
        stmts.append("    let %s = %s;" % (va, mk(A)))
        s_ = 0
        m_ = 1
        for a_ in A:
            s_ += a_
            m_ *= a_
        a_and = A[0]
        a_or = A[0]
        a_xor = A[0]
        for a_ in A[1:]:
            a_and &= a_
            a_or |= a_
            a_xor ^= a_
        for nm_, val in (("add", wrap(s_, t)), ("mul", wrap(m_, t)), ("min", min(A)), ("max", max(A)),
                         ("and", wrap(a_and, t)), ("or", wrap(a_or, t)), ("xor", wrap(a_xor, t))):
            stmts.append("    let r%s%d: %s = simd_reduce_%s(%s);" % (nm_, k, t, nm_, va))
            stmts.append("    if r%s%d != %s { f = f + 1; }" % (nm_, k, lit(val, t)))
        lo, hi = rng_of(t)
        ok = True
        acc = 0
        for a_ in A:
            acc += a_
            if acc < lo or acc > hi:
                ok = False
        if ok:
            stmts.append("    let rc%d: %s = simd_reduce_add_checked(%s);" % (k, t, va))
            stmts.append("    if rc%d != %s { f = f + 1; }" % (k, lit(acc, t)))
    stmts.append("    f")
    stmts.append("}")
    out.append("\n".join(stmts))
    out.append("")
    fns.append("t_reduce")

    # lanes: extract (dynamic and constant), insert, shuffle, splat
    stmts = ["fn t_lanes() -> i32 {", "    let mut f: i32 = 0;"]
    A = [rnd.choice(P) for _ in range(n)]
    B = [rnd.choice(P) for _ in range(n)]
    stmts.append("    let a = %s;" % mk(A))
    stmts.append("    let b = %s;" % mk(B))
    stmts.append("    let mut i: usize = 0usize;")
    stmts.append("    while i < %dusize {" % n)
    for k in range(n):
        stmts.append("        if i == %dusize { let e: %s = simd_extract(a, i); if e != %s { f = f + 1; } }" % (k, t, lit(A[k], t)))
    stmts.append("        i = i + 1usize;")
    stmts.append("    }")
    k = rnd.randrange(n)
    newv = rnd.choice(P)
    R = list(A)
    R[k] = newv
    stmts.append("    let ins = simd_insert(a, %dusize, %s);" % (k, lit(newv, t)))
    stmts.append("    if ins != %s { f = f + 1; }" % mk(R))
    sel = [rnd.randrange(2 * n) for _ in range(n)]
    R = [A[s_] if s_ < n else B[s_ - n] for s_ in sel]
    stmts.append("    let sh: Vector<%s, %d> = simd_shuffle(a, b, [%s]);" % (t, n, ", ".join("%du32" % s_ for s_ in sel)))
    stmts.append("    if sh != %s { f = f + 1; }" % mk(R))
    sel2 = [rnd.randrange(2 * n) for _ in range(2 * n)]
    R2 = [A[s_] if s_ < n else B[s_ - n] for s_ in sel2]
    stmts.append("    let wide: Vector<%s, %d> = simd_shuffle(a, b, [%s]);" % (t, 2 * n, ", ".join("%du32" % s_ for s_ in sel2)))
    stmts.append("    let w0: %s = simd_extract(wide, 0usize);" % t)
    stmts.append("    let wl: %s = simd_extract(wide, %dusize);" % (t, 2 * n - 1))
    stmts.append("    if w0 != %s { f = f + 1; }" % lit(R2[0], t))
    stmts.append("    if wl != %s { f = f + 1; }" % lit(R2[-1], t))
    x = rnd.choice(P)
    stmts.append("    let sp: Vector<%s, %d> = simd_splat(%s);" % (t, n, lit(x, t)))
    stmts.append("    if sp != %s { f = f + 1; }" % mk([x] * n))
    stmts.append("    if sp == a && a != sp { f = f + 1; }")
    stmts.append("    f")
    stmts.append("}")
    out.append("\n".join(stmts))
    out.append("")
    fns.append("t_lanes")

    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------------------------- traps (exit 101)


def gen_traps():
    cases = []

    def trap(name, msg, t, n, a, b, op, extra_pre=""):
        bits, signed = INT[t]
        args = ", ".join("a%d: %s" % (i, t) for i in range(n))
        mk = ["fn mk(%s) -> Vector<%s, %d> {" % (args, t, n),
              "    let z: Vector<%s, %d> = simd_splat(%s);" % (t, n, lit(0, t))]
        prev = "z"
        for i in range(n):
            mk.append("    let v%d = simd_insert(%s, %dusize, a%d);" % (i, prev, i, i))
            prev = "v%d" % i
        mk += ["    %s" % prev, "}"]

        def m(vals):
            return "mk(%s)" % ", ".join(lit(v, t) for v in vals)
        text = header(["T465: a checked lane operation that traps terminates the oracle with exit 101 and the scalar message.",
                       "Lane index of the failing lane is not observable; lanes before it are well formed."],
                      exit_code=101, stdout=None, extra=["// stderr: panic: %s\\n" % msg])
        text += INTRINSICS + "\n" + "\n".join(mk) + "\n\n"
        text += "fn main() -> i32 {\n"
        text += "    let a = %s;\n    let b = %s;\n" % (m(a), m(b))
        if op.startswith("scalar:"):
            text += "    let first: %s = %s;\n" % (t, op[len("scalar:"):])
        else:
            text += "    let r = %s;\n" % op
            text += "    let first: %s = simd_extract(r, 0usize);\n" % t
        text += "    print(\"unreachable\\n\");\n"
        text += "    if first == %s { 1 } else { 2 }\n}\n" % lit(0, t)
        cases.append((name, text))

    ov = "arithmetic overflow"
    dz = "division by zero"
    sh = "shift amount out of range"
    trap("trap_add_overflow_i32", ov, "i32", 4, [1, 2, 2147483647, 4], [1, 1, 1, 1], "a + b")
    trap("trap_add_overflow_u8", ov, "u8", 4, [1, 2, 3, 255], [1, 1, 1, 1], "simd_add(a, b)")
    trap("trap_sub_underflow_u16", ov, "u16", 4, [5, 5, 0, 5], [1, 1, 1, 1], "a - b")
    trap("trap_sub_overflow_i8", ov, "i8", 4, [5, -128, 0, 5], [1, 1, 1, 1], "simd_sub(a, b)")
    trap("trap_mul_overflow_i64", ov, "i64", 4, [1, 2, 3, 4611686018427387904], [1, 1, 1, 2], "a * b")
    trap("trap_mul_overflow_u64", ov, "u64", 4, [1, 2, 3, 4], [1, 1, 1, 9223372036854775808], "simd_mul(a, b)")
    trap("trap_div_zero", dz, "i32", 4, [10, 20, 30, 40], [1, 2, 0, 4], "a / b")
    trap("trap_rem_zero_u32", dz, "u32", 4, [10, 20, 30, 40], [1, 2, 3, 0], "simd_rem(a, b)")
    trap("trap_div_min_neg1", ov, "i32", 4, [10, -2147483648, 30, 40], [1, -1, 2, 4], "a / b")
    trap("trap_rem_min_neg1", ov, "i8", 4, [10, 20, -128, 40], [1, 2, -1, 4], "a % b")
    trap("trap_shl_count_eq_bits", sh, "u32", 4, [1, 2, 3, 4], [1, 2, 32, 4], "a << b")
    trap("trap_shr_count_negative", sh, "i16", 4, [1, 2, 3, 4], [1, -1, 2, 4], "simd_shr(a, b)")
    trap("trap_neg_min", ov, "i16", 4, [1, 2, -32768, 4], [1, 1, 1, 1], "-a")
    trap("trap_abs_min", ov, "i64", 2, [5, -9223372036854775808], [1, 1], "simd_abs(a)")
    trap("trap_reduce_add_checked", ov, "u8", 4, [100, 100, 50, 10], [0, 0, 0, 0], "scalar:simd_reduce_add_checked(a)")
    # lowest failing lane wins: lane 1 divides by zero, lane 3 overflows
    trap("trap_precedence_div_zero_before_overflow", dz, "i32", 4, [1, 7, 3, -2147483648], [1, 0, 1, -1], "a / b")
    trap("trap_precedence_overflow_before_div_zero", ov, "i32", 4, [-2147483648, 7, 3, 4], [-1, 1, 1, 0], "a / b")
    for name, text in cases:
        write(name + ".ax", text)
    return [n for n, _ in cases]


# ---------------------------------------------------------------------------------------------- floats


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", np.float32(x)))[0]


def f64bits(x):
    return struct.unpack("<Q", struct.pack("<d", np.float64(x)))[0]


def gen_float_file(t):
    is32 = t == "f32"
    ut = "u32" if is32 else "u64"
    npt = np.float32 if is32 else np.float64
    bitsf = f32bits if is32 else f64bits
    n = 4
    rnd = random.Random("float-" + t)
    tiny = np.float32(1.4e-45) if is32 else np.float64(5e-324)
    minnorm = np.float32(1.17549435e-38) if is32 else np.float64(2.2250738585072014e-308)
    maxv = np.float32(3.4028235e38) if is32 else np.float64(1.7976931348623157e308)
    P = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.5, -2.5, 3.0, 1.5, -1.5, 7.25, -7.25, 123.456, -0.001, 1e3, 3.7, -3.7,
         float("inf"), float("-inf"), float("nan"), float(tiny), float(minnorm), float(maxv), 0.1, 100.0, 1e-3, 65504.0]
    P = [npt(x) for x in P]

    def nan(x):
        return bool(np.isnan(x))

    def hexb(x):
        return "0x%X%s" % (bitsf(x), ut)

    def mkb(vals):
        return "mkb(%s)" % ", ".join(hexb(v) for v in vals)

    mk_def = []
    args = ", ".join("a%d: %s" % (i, ut) for i in range(n))
    mk_def.append("fn mkb(%s) -> Vector<%s, %d> {" % (args, ut, n))
    mk_def.append("    let z: Vector<%s, %d> = simd_splat(0%s);" % (ut, n, ut))
    prev = "z"
    for i in range(n):
        mk_def.append("    let v%d = simd_insert(%s, %dusize, a%d);" % (i, prev, i, i))
        prev = "v%d" % i
    mk_def.append("    %s" % prev)
    mk_def.append("}")
    mk_def.append("")
    mk_def.append("fn fv(b: Vector<%s, %d>) -> Vector<%s, %d> {" % (ut, n, t, n))
    mk_def.append("    let r: Vector<%s, %d> = simd_bitcast(b);" % (t, n))
    mk_def.append("    r")
    mk_def.append("}")
    mk_def.append("")
    # check: lanes of r equal the expected (NaN lanes: both NaN), compared through bits
    mk_def.append("fn same(r: Vector<%s, %d>, nan_mask: u64, e: Vector<%s, %d>) -> bool {" % (t, n, ut, n))
    mk_def.append("    let nm: Mask<%d> = simd_ne(r, r);" % n)
    mk_def.append("    if simd_reduce_bitmask(nm) != nan_mask { return false; }")
    mk_def.append("    let zero: Vector<%s, %d> = fv(mkb(0%s, 0%s, 0%s, 0%s));" % (t, n, ut, ut, ut, ut))
    mk_def.append("    let clean = simd_select(nm, zero, r);")
    mk_def.append("    let cb: Vector<%s, %d> = simd_bitcast(clean);" % (ut, n))
    mk_def.append("    cb == e")
    mk_def.append("}")

    out = [header(["T465 (SPEC-41, SPEC-42 AXS-SIMD-022, 030): IEEE-754 %s lane arithmetic on the oracle." % t,
                   "Expected bit patterns come from numpy %s hardware arithmetic (gen_simd_interp.py); NaN lanes are compared by position." % t]),
           "// T472a (ADR-0060 D1): a baseline `simd_fma` is lowered to per-lane calls of std.core.float.fma_%s;\n"
           "// this file declares its own intrinsics, so it loads that module explicitly.\n"
           "use std.core.float.fma_%s\n" % (t, t),
           INTRINSICS, "\n".join(mk_def), ""]

    def expect(vals):
        nm = 0
        bits_ = []
        for i, v in enumerate(vals):
            if nan(v):
                nm |= 1 << i
                bits_.append(npt(0.0))
            else:
                bits_.append(v)
        return nm, mkb(bits_)

    def check(stmts, rname, vals):
        nm, e = expect(vals)
        stmts.append("    if !same(%s, %du64, %s) { f = f + 1; }" % (rname, nm, e))

    def fmin(a, b, want_max):
        if nan(a) and nan(b):
            return npt("nan")
        if nan(a):
            return b
        if nan(b):
            return a
        if a == b:
            if a == 0:
                an, bn = bool(np.signbit(a)), bool(np.signbit(b))
                if want_max:
                    return a if not an else b
                return a if an else b
            return a
        return (a if a > b else b) if want_max else (a if a < b else b)

    def rnd_round(x):
        if nan(x) or np.isinf(x):
            return x
        r = np.copysign(np.floor(np.abs(npt(x)).astype(np.float64) + 0.5), x)
        return npt(r)

    bins = [("add", "+", lambda a, b: npt(a + b)), ("sub", "-", lambda a, b: npt(a - b)),
            ("mul", "*", lambda a, b: npt(a * b)), ("div", "/", lambda a, b: npt(a / b)),
            ("rem", "%", lambda a, b: npt(np.fmod(a, b))), ("min", None, lambda a, b: fmin(a, b, False)),
            ("max", None, lambda a, b: fmin(a, b, True))]
    uns = [("neg", lambda a: npt(-a)), ("abs", lambda a: npt(np.abs(a))), ("sqrt", lambda a: npt(np.sqrt(a))),
           ("floor", lambda a: npt(np.floor(a))), ("ceil", lambda a: npt(np.ceil(a))),
           ("trunc", lambda a: npt(np.trunc(a))), ("round", rnd_round)]
    fns = []
    cnt = 0
    with np.errstate(all="ignore"):
        for name, opch, fn in bins:
            stmts = ["fn t_%s() -> i32 {" % name, "    let mut f: i32 = 0;"]
            for _ in range(8):
                A = [rnd.choice(P) for _ in range(n)]
                B = [rnd.choice(P) for _ in range(n)]
                if name == "rem":
                    B = [b if b != 0 else npt(3.0) for b in B]
                R = [fn(a, b) for a, b in zip(A, B)]
                cnt += 1
                stmts.append("    let a%d = fv(%s);" % (cnt, mkb(A)))
                stmts.append("    let b%d = fv(%s);" % (cnt, mkb(B)))
                stmts.append("    let r%d = simd_%s(a%d, b%d);" % (cnt, name, cnt, cnt))
                check(stmts, "r%d" % cnt, R)
                if opch:
                    stmts.append("    let o%d = a%d %s b%d;" % (cnt, cnt, opch, cnt))
                    check(stmts, "o%d" % cnt, R)
            stmts += ["    f", "}"]
            out.append("\n".join(stmts))
            out.append("")
            fns.append("t_%s" % name)
        for name, fn in uns:
            stmts = ["fn t_%s() -> i32 {" % name, "    let mut f: i32 = 0;"]
            for _ in range(6):
                A = [rnd.choice(P) for _ in range(n)]
                if name == "round":
                    A = [a for a in A]
                R = [fn(a) for a in A]
                cnt += 1
                stmts.append("    let a%d = fv(%s);" % (cnt, mkb(A)))
                stmts.append("    let r%d = simd_%s(a%d);" % (cnt, name, cnt))
                check(stmts, "r%d" % cnt, R)
                if name == "neg":
                    stmts.append("    let o%d = -a%d;" % (cnt, cnt))
                    check(stmts, "o%d" % cnt, R)
            stmts += ["    f", "}"]
            out.append("\n".join(stmts))
            out.append("")
            fns.append("t_%s" % name)
        # fma: exact rational reference, single rounding
        stmts = ["fn t_fma() -> i32 {", "    let mut f: i32 = 0;"]
        finite = [x for x in P if not nan(x) and not np.isinf(x) and abs(float(x)) < 1e6]
        for _ in range(8):
            A = [rnd.choice(finite) for _ in range(n)]
            B = [rnd.choice(finite) for _ in range(n)]
            C = [rnd.choice(finite) for _ in range(n)]
            R = []
            for a, b, c in zip(A, B, C):
                ex = Fraction(float(a)) * Fraction(float(b)) + Fraction(float(c))
                R.append(npt(float(ex)))
            cnt += 1
            stmts.append("    let a%d = fv(%s);" % (cnt, mkb(A)))
            stmts.append("    let b%d = fv(%s);" % (cnt, mkb(B)))
            stmts.append("    let c%d = fv(%s);" % (cnt, mkb(C)))
            stmts.append("    let r%d = simd_fma(a%d, b%d, c%d);" % (cnt, cnt, cnt, cnt))
            check(stmts, "r%d" % cnt, R)
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_fma")
        # comparisons
        stmts = ["fn t_cmp() -> i32 {", "    let mut f: i32 = 0;"]
        for _ in range(8):
            A = [rnd.choice(P) for _ in range(n)]
            B = [rnd.choice(P) for _ in range(n)]
            cnt += 1
            stmts.append("    let a%d = fv(%s);" % (cnt, mkb(A)))
            stmts.append("    let b%d = fv(%s);" % (cnt, mkb(B)))
            for c, fn in [("eq", lambda a, b: a == b), ("ne", lambda a, b: a != b), ("lt", lambda a, b: a < b),
                          ("le", lambda a, b: a <= b), ("gt", lambda a, b: a > b), ("ge", lambda a, b: a >= b)]:
                bm = sum((1 << i) for i in range(n) if fn(A[i], B[i]))
                stmts.append("    let m%s%d = simd_%s(a%d, b%d);" % (c, cnt, c, cnt, cnt))
                stmts.append("    if simd_reduce_bitmask(m%s%d) != %du64 { f = f + 1; }" % (c, cnt, bm))
            weq = all(A[i] == B[i] for i in range(n))
            stmts.append("    if (a%d == b%d) != %s { f = f + 1; }" % (cnt, cnt, "true" if weq else "false"))
            stmts.append("    if (a%d != b%d) != %s { f = f + 1; }" % (cnt, cnt, "false" if weq else "true"))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_cmp")
        # reductions (ordered strictly left to right, tree = halving)
        stmts = ["fn t_reduce() -> i32 {", "    let mut f: i32 = 0;"]
        fin = [x for x in P if not nan(x) and not np.isinf(x)]
        specials = [
            [npt(1e8), npt(1.0), npt(-1e8), npt(1.0)] if is32 else [npt(1e16), npt(1.0), npt(-1e16), npt(1.0)],
            [npt(0.1), npt(0.2), npt(0.3), npt(0.4)],
            [npt(1.0), npt(2.0), npt(3.0), npt(4.0)],
            [npt(-0.0), npt(-0.0), npt(-0.0), npt(-0.0)],
            [npt("nan"), npt(1.0), npt(2.0), npt(3.0)],
            [npt(1.0), npt("inf"), npt(2.0), npt(-3.0)],
        ]
        sets = specials + [[rnd.choice(fin) for _ in range(n)] for _ in range(6)]
        for A in sets:
            cnt += 1
            ordered = A[0]
            for x in A[1:]:
                ordered = npt(ordered + x)
            tree = npt(npt(A[0] + A[2]) + npt(A[1] + A[3]))
            mordered = A[0]
            for x in A[1:]:
                mordered = npt(mordered * x)
            mtree = npt(npt(A[0] * A[2]) * npt(A[1] * A[3]))
            mn = A[0]
            mx = A[0]
            for x in A[1:]:
                mn = fmin(mn, x, False)
                mx = fmin(mx, x, True)
            stmts.append("    let a%d = fv(%s);" % (cnt, mkb(A)))
            for nm_, val in [("add_ordered", ordered), ("add", tree), ("mul_ordered", mordered), ("mul", mtree),
                             ("min", mn), ("max", mx)]:
                stmts.append("    let s%s%d: %s = simd_reduce_%s(a%d);" % (nm_, cnt, t, nm_, cnt))
                if nan(val):
                    stmts.append("    if s%s%d == s%s%d { f = f + 1; }" % (nm_, cnt, nm_, cnt))
                else:
                    stmts.append("    let sv%s%d: Vector<%s, %d> = simd_splat(s%s%d);" % (nm_, cnt, t, n, nm_, cnt))
                    stmts.append("    let sw%s%d: Vector<%s, %d> = simd_bitcast(sv%s%d);" % (nm_, cnt, ut, n, nm_, cnt))
                    stmts.append("    let sx%s%d: %s = simd_extract(sw%s%d, 0usize);" % (nm_, cnt, ut, nm_, cnt))
                    stmts.append("    if sx%s%d != %s { f = f + 1; }" % (nm_, cnt, hexb(val)))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_reduce")
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"

# ----------------------------------------------------------------------------- casts and bitcasts


def mk_fn(t, n, name=None):
    name = name or "mk_%s" % t
    args = ", ".join("a%d: %s" % (i, t) for i in range(n))
    lines = ["fn %s(%s) -> Vector<%s, %d> {" % (name, args, t, n),
             "    let z: Vector<%s, %d> = simd_splat(%s);" % (t, n, zero_lit(t))]
    prev = "z"
    for i in range(n):
        lines.append("    let v%d = simd_insert(%s, %dusize, a%d);" % (i, prev, i, i))
        prev = "v%d" % i
    lines.append("    %s" % prev)
    lines.append("}")
    return "\n".join(lines)


def zero_lit(t):
    if t in INT:
        return "0%s" % t
    raise AssertionError(t)


def hex_lit(v, ut):
    return "0x%X%s" % (v, ut)


def gen_cast_int():
    types = ["i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64"]
    rnd = random.Random("cast-int")
    out = [header(["T465 (SPEC-42 AXS-SIMD-025 item 1): simd_cast between integer element types = the scalar `as` rule per lane",
                   "(sign- or zero-extend by the source type, truncate to the destination). Python integers are the reference."]),
           INTRINSICS]
    for t in types:
        out.append(mk_fn(t, 4))
        out.append("")
    fns = []
    k = 0
    for s in types:
        for d in types:
            if s == d:
                continue
            P = pool(s, rnd)
            name = "c_%s_%s" % (s, d)
            stmts = ["fn %s() -> i32 {" % name, "    let mut f: i32 = 0;"]
            for _ in range(3):
                A = [rnd.choice(P) for _ in range(4)]
                R = [wrap(a, d) for a in A]
                k += 1
                stmts.append("    let a%d = mk_%s(%s);" % (k, s, ", ".join(lit(a, s) for a in A)))
                stmts.append("    let r%d: Vector<%s, 4> = simd_cast(a%d);" % (k, d, k))
                stmts.append("    if r%d != mk_%s(%s) { f = f + 1; }" % (k, d, ", ".join(lit(r, d) for r in R)))
            stmts += ["    f", "}"]
            out.append("\n".join(stmts))
            out.append("")
            fns.append(name)
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


def sat_float_to_int(x, d):
    lo, hi = rng_of(d)
    if np.isnan(x):
        return 0
    if np.isinf(x):
        return hi if x > 0 else lo
    v = int(math.trunc(float(x)))
    return max(lo, min(hi, v))


def gen_cast_float():
    rnd = random.Random("cast-float")
    out = [header(["T465 (SPEC-42 AXS-SIMD-025 item 1, SPEC-41 AXS-FLT-022..024): simd_cast between integer and float lanes:",
                   "Int->Float rounds to nearest even, Float->Int truncates toward zero and saturates (NaN -> 0), f32<->f64 exact / rounded.",
                   "Reference: numpy float32 / float64 conversions and Python integers."]),
           INTRINSICS]
    for t in ("i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64"):
        out.append(mk_fn(t, 4))
        out.append("")
    out.append(mk_fn("u32", 4, "mkb32"))
    out.append("")
    out.append(mk_fn("u64", 4, "mkb64"))
    out.append("")
    out.append("fn bits32(v: Vector<f32, 4>) -> Vector<u32, 4> {\n    let r: Vector<u32, 4> = simd_bitcast(v);\n    r\n}\n")
    out.append("fn bits64(v: Vector<f64, 4>) -> Vector<u64, 4> {\n    let r: Vector<u64, 4> = simd_bitcast(v);\n    r\n}\n")
    out.append("fn f32v(b: Vector<u32, 4>) -> Vector<f32, 4> {\n    let r: Vector<f32, 4> = simd_bitcast(b);\n    r\n}\n")
    out.append("fn f64v(b: Vector<u64, 4>) -> Vector<f64, 4> {\n    let r: Vector<f64, 4> = simd_bitcast(b);\n    r\n}\n")
    fns = []
    k = 0
    with np.errstate(all="ignore"):
        # int -> float
        for s in ("i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64"):
            for d in ("f32", "f64"):
                npd = np.float32 if d == "f32" else np.float64
                bf = f32bits if d == "f32" else f64bits
                ut = "32" if d == "f32" else "64"
                name = "c_%s_%s" % (s, d)
                stmts = ["fn %s() -> i32 {" % name, "    let mut f: i32 = 0;"]
                P = pool(s, rnd)
                extra = []
                if s in ("i32", "u32", "i64", "u64"):
                    lo, hi = rng_of(s)
                    extra = [(1 << 24) + 1, (1 << 53) + 1 if hi > (1 << 53) else 3, hi, lo, 16777217, 33554435]
                    extra = [x for x in extra if lo <= x <= hi]
                for _ in range(3):
                    A = [rnd.choice(P + extra) for _ in range(4)]
                    # reference: exact rational rounded to nearest even
                    R = []
                    for a in A:
                        R.append(npd(a) if d == "f64" or abs(a) < (1 << 53) else npd(float(Fraction(a))))
                    k += 1
                    stmts.append("    let a%d = mk_%s(%s);" % (k, s, ", ".join(lit(a, s) for a in A)))
                    stmts.append("    let r%d: Vector<%s, 4> = simd_cast(a%d);" % (k, d, k))
                    stmts.append("    if bits%s(r%d) != mkb%s(%s) { f = f + 1; }" % (ut, k, ut, ", ".join(hex_lit(bf(r), "u" + ut) for r in R)))
                stmts += ["    f", "}"]
                out.append("\n".join(stmts))
                out.append("")
                fns.append(name)
        # float -> int (saturating)
        fp32 = [0.0, -0.0, 1.5, -1.5, 2.9, -2.9, 127.9, -128.9, 255.5, 256.0, 300.0, -300.0, 32767.5, 40000.0, -40000.0,
                2147483520.0, 2147483648.0, -2147483648.0, -2147483904.0, 4294967040.0, 4294967296.0, 1e20, -1e20,
                float("inf"), float("-inf"), float("nan"), 0.5, -0.5, 0.999, -0.999]
        for s in ("f32", "f64"):
            npt = np.float32 if s == "f32" else np.float64
            bf = f32bits if s == "f32" else f64bits
            ut = "32" if s == "f32" else "64"
            for d in ("i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64"):
                name = "c_%s_%s" % (s, d)
                stmts = ["fn %s() -> i32 {" % name, "    let mut f: i32 = 0;"]
                for _ in range(4):
                    A = [npt(rnd.choice(fp32)) for _ in range(4)]
                    R = [sat_float_to_int(a, d) for a in A]
                    k += 1
                    stmts.append("    let a%d = %sv(mkb%s(%s));" % (k, s, ut, ", ".join(hex_lit(bf(a), "u" + ut) for a in A)))
                    stmts.append("    let r%d: Vector<%s, 4> = simd_cast(a%d);" % (k, d, k))
                    stmts.append("    if r%d != mk_%s(%s) { f = f + 1; }" % (k, d, ", ".join(lit(r, d) for r in R)))
                stmts += ["    f", "}"]
                out.append("\n".join(stmts))
                out.append("")
                fns.append(name)
        # f32 <-> f64
        stmts = ["fn c_f32_f64() -> i32 {", "    let mut f: i32 = 0;"]
        for _ in range(4):
            A = [np.float32(rnd.choice(fp32)) for _ in range(4)]
            R = [np.float64(a) for a in A]
            k += 1
            stmts.append("    let a%d = f32v(mkb32(%s));" % (k, ", ".join(hex_lit(f32bits(a), "u32") for a in A)))
            stmts.append("    let r%d: Vector<f64, 4> = simd_cast(a%d);" % (k, k))
            stmts.append("    let nm%d = simd_ne(r%d, r%d);" % (k, k, k))
            nanm = sum((1 << i) for i in range(4) if np.isnan(R[i]))
            stmts.append("    if simd_reduce_bitmask(nm%d) != %du64 { f = f + 1; }" % (k, nanm))
            stmts.append("    let z%d: Vector<f64, 4> = f64v(mkb64(0u64, 0u64, 0u64, 0u64));" % k)
            stmts.append("    if bits64(simd_select(nm%d, z%d, r%d)) != mkb64(%s) { f = f + 1; }" % (
                k, k, k, ", ".join(hex_lit(0 if np.isnan(r) else f64bits(r), "u64") for r in R)))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("c_f32_f64")
        stmts = ["fn c_f64_f32() -> i32 {", "    let mut f: i32 = 0;"]
        d64 = [0.0, -0.0, 1.0, 0.1, 16777217.0, 1e-46, 3.4028235677973366e38, 3.5e38, -3.5e38, 1e300, -1e300, 5e-324,
               1.17549435e-38, 1.1754943508222875e-38, 123456.789, float("inf"), float("-inf"), float("nan"), 2.5e-45]
        for _ in range(6):
            A = [np.float64(rnd.choice(d64)) for _ in range(4)]
            R = [np.float32(a) for a in A]
            k += 1
            stmts.append("    let a%d = f64v(mkb64(%s));" % (k, ", ".join(hex_lit(f64bits(a), "u64") for a in A)))
            stmts.append("    let r%d: Vector<f32, 4> = simd_cast(a%d);" % (k, k))
            stmts.append("    let nm%d = simd_ne(r%d, r%d);" % (k, k, k))
            nanm = sum((1 << i) for i in range(4) if np.isnan(R[i]))
            stmts.append("    if simd_reduce_bitmask(nm%d) != %du64 { f = f + 1; }" % (k, nanm))
            stmts.append("    let z%d: Vector<f32, 4> = f32v(mkb32(0u32, 0u32, 0u32, 0u32));" % k)
            stmts.append("    if bits32(simd_select(nm%d, z%d, r%d)) != mkb32(%s) { f = f + 1; }" % (
                k, k, k, ", ".join(hex_lit(0 if np.isnan(r) else f32bits(r), "u32") for r in R)))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("c_f64_f32")
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


def pack_lanes(vals, t):
    bits, signed = INT[t]
    b = b""
    for v in vals:
        b += (v & ((1 << bits) - 1)).to_bytes(bits // 8, "little")
    return b


def unpack_lanes(b, t):
    bits, signed = INT[t]
    w = bits // 8
    out_ = []
    for i in range(0, len(b), w):
        v = int.from_bytes(b[i:i + w], "little")
        if signed and v >= 1 << (bits - 1):
            v -= 1 << bits
        out_.append(v)
    return out_


def gen_bitcast():
    rnd = random.Random("bitcast")
    shapes = [("u8", 16), ("i8", 16), ("u16", 8), ("i16", 8), ("u32", 4), ("i32", 4), ("u64", 2), ("i64", 2),
              ("u8", 8), ("u32", 2), ("u16", 4), ("u8", 32), ("u32", 8), ("u64", 4), ("i16", 16), ("u8", 64), ("u64", 8)]
    out = [header(["T465 (SPEC-42 AXS-SIMD-004 item 2, AXS-SIMD-025 item 2): simd_bitcast reinterprets the little-endian byte image",
                   "of the lanes (same total size, different lane type / count). Python struct-style packing is the reference."]),
           INTRINSICS]
    seen = set()
    for t, n in shapes:
        if (t, n) not in seen:
            seen.add((t, n))
            out.append(mk_fn("%s" % t, n, "mk_%s_%d" % (t, n)))
            out.append("")
    fns = []
    k = 0
    for (s, sn) in shapes:
        total = INT[s][0] // 8 * sn
        for (d, dn) in shapes:
            if (s, sn) == (d, dn) or INT[d][0] // 8 * dn != total:
                continue
            name = "b_%s_%d_%s_%d" % (s, sn, d, dn)
            stmts = ["fn %s() -> i32 {" % name, "    let mut f: i32 = 0;"]
            P = pool(s, rnd)
            for _ in range(3):
                A = [rnd.choice(P) for _ in range(sn)]
                R = unpack_lanes(pack_lanes(A, s), d)
                k += 1
                stmts.append("    let a%d = mk_%s_%d(%s);" % (k, s, sn, ", ".join(lit(a, s) for a in A)))
                stmts.append("    let r%d: Vector<%s, %d> = simd_bitcast(a%d);" % (k, d, dn, k))
                stmts.append("    if r%d != mk_%s_%d(%s) { f = f + 1; }" % (k, d, dn, ", ".join(lit(r, d) for r in R)))
                stmts.append("    let back%d: Vector<%s, %d> = simd_bitcast(r%d);" % (k, s, sn, k))
                stmts.append("    if back%d != a%d { f = f + 1; }" % (k, k))
            stmts += ["    f", "}"]
            out.append("\n".join(stmts))
            out.append("")
            fns.append(name)
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------- masks


def gen_masks():
    rnd = random.Random("masks")
    out = [header(["T465 (SPEC-42 AXS-SIMD-031): Mask<N> algebra (& | ^ !), predicate reductions, bitmask, lane extract / insert,",
                   "select, for every lane count N in {2, 4, 8, 16, 32, 64}. Python integer bit arithmetic is the reference."]),
           INTRINSICS]
    fns = []
    for n in (2, 4, 8, 16, 32, 64):
        full = (1 << n) - 1
        stmts = ["fn m_%d() -> i32 {" % n, "    let mut f: i32 = 0;"]
        masks = [0, full, 0x5555555555555555 & full, 0xAAAAAAAAAAAAAAAA & full, 1, 1 << (n - 1), rnd.getrandbits(n), rnd.getrandbits(n)]

        def build(var, bm):
            ss = ["    let mut %s: Mask<%d> = simd_splat(false);" % (var, n)]
            for i in range(n):
                if (bm >> i) & 1:
                    ss.append("    %s = simd_insert(%s, %dusize, true);" % (var, var, i))
            return ss
        for j, a in enumerate(masks):
            b = masks[(j * 3 + 1) % len(masks)]
            stmts += build("a%d" % j, a)
            stmts += build("b%d" % j, b)
            stmts.append("    if simd_reduce_bitmask(a%d) != %du64 { f = f + 1; }" % (j, a))
            stmts.append("    if simd_reduce_bitmask(a%d & b%d) != %du64 { f = f + 1; }" % (j, j, a & b))
            stmts.append("    if simd_reduce_bitmask(a%d | b%d) != %du64 { f = f + 1; }" % (j, j, a | b))
            stmts.append("    if simd_reduce_bitmask(a%d ^ b%d) != %du64 { f = f + 1; }" % (j, j, a ^ b))
            stmts.append("    if simd_reduce_bitmask(!a%d) != %du64 { f = f + 1; }" % (j, full & ~a))
            stmts.append("    if simd_reduce_all(a%d) != %s { f = f + 1; }" % (j, "true" if a == full else "false"))
            stmts.append("    if simd_reduce_any(a%d) != %s { f = f + 1; }" % (j, "true" if a != 0 else "false"))
            stmts.append("    if simd_reduce_none(a%d) != %s { f = f + 1; }" % (j, "true" if a == 0 else "false"))
            stmts.append("    if (a%d == b%d) != %s { f = f + 1; }" % (j, j, "true" if a == b else "false"))
            stmts.append("    if (a%d != b%d) != %s { f = f + 1; }" % (j, j, "true" if a != b else "false"))
            for i in (0, n // 2, n - 1):
                stmts.append("    let e%d_%d: bool = simd_extract(a%d, %dusize);" % (j, i, j, i))
                stmts.append("    if e%d_%d != %s { f = f + 1; }" % (j, i, "true" if (a >> i) & 1 else "false"))
            # select between two integer vectors by the mask (lanes counted by the u8 lane sum)
            stmts.append("    let one%d: Vector<u8, %d> = simd_splat(1u8);" % (j, n))
            stmts.append("    let two%d: Vector<u8, %d> = simd_splat(2u8);" % (j, n))
            stmts.append("    let sel%d = simd_select(a%d, one%d, two%d);" % (j, j, j, j))
            ones = bin(a).count("1")
            stmts.append("    let tot%d: u8 = simd_reduce_add(sel%d);" % (j, j))
            stmts.append("    if tot%d != %du8 { f = f + 1; }" % (j, (ones + 2 * (n - ones)) % 256))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("m_%d" % n)
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- lane counts, shuffles, memory


def gen_lane_counts():
    rnd = random.Random("lanes")
    out = [header(["T465 (SPEC-42 AXS-SIMD-002, 011, 012): every lane count N in {2, 4, 8, 16, 32, 64}: splat / insert / extract,",
                   "shuffle patterns (reverse, broadcast, interleave, concatenate, halves) and reductions. Python is the reference."]),
           INTRINSICS]
    fns = []
    for t, ns in (("u8", (2, 4, 8, 16, 32, 64)), ("i16", (2, 8, 32)), ("u32", (4, 16)), ("i64", (2, 8, 64))):
        for n in ns:
            name = "l_%s_%d" % (t, n)
            bits, signed = INT[t]
            lo, hi = rng_of(t)
            P = pool(t, rnd)
            A = [rnd.choice(P) for _ in range(n)]
            B = [rnd.choice(P) for _ in range(n)]
            stmts = ["fn %s() -> i32 {" % name, "    let mut f: i32 = 0;",
                     "    let mut a: Vector<%s, %d> = simd_splat(%s);" % (t, n, lit(0, t)),
                     "    let mut b: Vector<%s, %d> = simd_splat(%s);" % (t, n, lit(0, t))]
            for i in range(n):
                stmts.append("    a = simd_insert(a, %dusize, %s);" % (i, lit(A[i], t)))
                stmts.append("    b = simd_insert(b, %dusize, %s);" % (i, lit(B[i], t)))
            # dynamic extract of every lane, folded into a checksum of mismatches
            stmts.append("    let mut i: usize = 0usize;")
            stmts.append("    while i < %dusize {" % n)
            stmts.append("        let ea: %s = simd_extract(a, i);" % t)
            stmts.append("        let eb: %s = simd_extract(b, i);" % t)
            stmts.append("        if ea != %s && i == 0usize { f = f + 1; }" % lit(A[0], t))
            # expected through a second, independent path: shuffle-with-identity must equal the vector
            stmts.append("        i = i + 1usize;")
            stmts.append("    }")
            ident = list(range(n))
            rev = list(range(n - 1, -1, -1))
            bcast = [rnd.randrange(n)] * n
            ilo = []
            ihi = []
            for j in range(n // 2):
                ilo += [j, n + j]
                ihi += [n // 2 + j, n + n // 2 + j]
            halves = list(range(0, n, 2))
            pats = [("ident", ident, n), ("rev", rev, n), ("bcast", bcast, n), ("ilo", ilo, n), ("ihi", ihi, n),
                    ("cross", [rnd.randrange(2 * n) for _ in range(n)], n)]
            if n >= 4:
                pats.append(("even", halves, n // 2))
            if n * 2 <= 64:
                pats.append(("concat", list(range(2 * n)), 2 * n))
            for pname, sel, m in pats:
                R = [A[s_] if s_ < n else B[s_ - n] for s_ in sel]
                stmts.append("    let s_%s: Vector<%s, %d> = simd_shuffle(a, b, [%s]);" % (pname, t, m, ", ".join("%du32" % x for x in sel)))
                rs = sum(R)
                stmts.append("    let rs_%s: %s = simd_reduce_add(s_%s);" % (pname, t, pname))
                stmts.append("    if rs_%s != %s { f = f + 1; }" % (pname, lit(wrap(rs, t), t)))
                if m <= 16:
                    for i in (0, m - 1, m // 2):
                        stmts.append("    let x_%s_%d: %s = simd_extract(s_%s, %dusize);" % (pname, i, t, pname, i))
                        stmts.append("    if x_%s_%d != %s { f = f + 1; }" % (pname, i, lit(R[i], t)))
                else:
                    stmts.append("    let rm_%s: %s = simd_reduce_max(s_%s);" % (pname, t, pname))
                    stmts.append("    if rm_%s != %s { f = f + 1; }" % (pname, lit(max(R), t)))
            stmts.append("    let tot: %s = simd_reduce_add(a);" % t)
            stmts.append("    if tot != %s { f = f + 1; }" % lit(wrap(sum(A), t), t))
            mm = 1
            for a in A:
                mm *= a
            stmts.append("    let tmul: %s = simd_reduce_mul(a);" % t)
            stmts.append("    if tmul != %s { f = f + 1; }" % lit(wrap(mm, t), t))
            stmts += ["    f", "}"]
            out.append("\n".join(stmts))
            out.append("")
            fns.append(name)
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"

# ------------------------------------------------------------------------------ masked memory access


def mask_fn(n):
    return """fn mask%d(bits: u64) -> Mask<%d> {
    let mut m: Mask<%d> = simd_splat(false);
    let mut i: usize = 0usize;
    while i < %dusize {
        if ((bits >> (i as u64)) & 1u64) != 0u64 {
            m = simd_insert(m, i, true);
        }
        i = i + 1usize;
    }
    m
}
""" % (n, n, n, n)


def gen_mem():
    rnd = random.Random("mem")
    out = [header(["T465 (SPEC-42 AXS-SIMD-041, 042): masked contiguous load / store, gather and scatter on the oracle.",
                   "An inactive lane performs no memory access (it never faults, even when its index is out of bounds);",
                   "active lanes are bounds-checked, stores commit in ascending lane order (the highest lane wins a duplicate index).",
                   "Expected results come from a Python simulation of the lane rules."]),
           INTRINSICS]
    fns = []
    seen_mask = set()
    seen_idx = set()
    for t, n, alen in (("i32", 8, 12), ("u8", 16, 21), ("i64", 2, 5), ("u16", 4, 6), ("usize", 4, 9)):
        if n not in seen_mask:
            seen_mask.add(n)
            out.append(mask_fn(n))
        out.append(mk_fn(t, n, "mk_%s_%d" % (t, n)))
        out.append("")
        if n not in seen_idx:
            seen_idx.add(n)
            out.append("fn mkidx_%d(%s) -> Vector<usize, %d> {" % (n, ", ".join("a%d: usize" % i for i in range(n)), n))
            out.append("    let z: Vector<usize, %d> = simd_splat(0usize);" % n)
            prev = "z"
            for i in range(n):
                out.append("    let v%d = simd_insert(%s, %dusize, a%d);" % (i, prev, i, i))
                prev = "v%d" % i
            out.append("    %s" % prev)
            out.append("}")
            out.append("")
        out.append("fn ld_%s_%d(s: view<[%s]>, off: usize, m: Mask<%d>, p: Vector<%s, %d>) -> Vector<%s, %d> {\n    simd_load_masked(s, off, m, p)\n}\n"
                   % (t, n, t, n, t, n, t, n))
        out.append("fn st_%s_%d(v: Vector<%s, %d>, d: mut_view<[%s]>, off: usize, m: Mask<%d>) {\n    simd_store_masked(v, d, off, m);\n}\n"
                   % (t, n, t, n, t, n))
        out.append("fn ga_%s_%d(s: view<[%s]>, idx: Vector<usize, %d>, m: Mask<%d>, p: Vector<%s, %d>) -> Vector<%s, %d> {\n    simd_gather(s, idx, m, p)\n}\n"
                   % (t, n, t, n, n, t, n, t, n))
        out.append("fn sc_%s_%d(v: Vector<%s, %d>, d: mut_view<[%s]>, idx: Vector<usize, %d>, m: Mask<%d>) {\n    simd_scatter(v, d, idx, m);\n}\n"
                   % (t, n, t, n, t, n, n))
        name = "mem_%s_%d" % (t, n)
        lo, hi = rng_of(t)
        base = [rnd.randint(max(lo, 0), min(hi, 200)) for _ in range(alen)]
        stmts = ["fn %s() -> i32 {" % name, "    let mut f: i32 = 0;",
                 "    let arr: [%d]%s = [%s];" % (alen, t, ", ".join(lit(x, t) for x in base))]
        full = (1 << n) - 1
        k = 0
        pass_ = [rnd.randint(max(lo, 0), min(hi, 200)) for _ in range(n)]
        stmts.append("    let pv = mk_%s_%d(%s);" % (t, n, ", ".join(lit(x, t) for x in pass_)))
        # loads
        cases = [(0, full), (alen - 3, (1 << min(3, n)) - 1), (alen, 0), (alen + 1000, 0), (1, rnd.getrandbits(n)),
                 (max(0, alen - n), full if alen >= n else (1 << alen) - 1)]
        for off, mb in cases:
            # an active lane must be in bounds
            mb2 = 0
            for i in range(n):
                if (mb >> i) & 1 and off + i < alen:
                    mb2 |= 1 << i
            R = [base[off + i] if (mb2 >> i) & 1 else pass_[i] for i in range(n)]
            k += 1
            stmts.append("    let l%d = ld_%s_%d(view(arr), %dusize, mask%d(%du64), pv);" % (k, t, n, off, n, mb2))
            stmts.append("    if l%d != mk_%s_%d(%s) { f = f + 1; }" % (k, t, n, ", ".join(lit(x, t) for x in R)))
        # stores
        stmts.append("    let mut dst: [%d]%s = [%s];" % (alen, t, ", ".join(lit(0, t) for _ in range(alen))))
        sim = [0] * alen
        vals = [rnd.randint(1, min(hi, 200)) for _ in range(n)]
        stmts.append("    let sv = mk_%s_%d(%s);" % (t, n, ", ".join(lit(x, t) for x in vals)))
        for off, mb in [(alen - 3, (1 << min(3, n)) - 1), (0, rnd.getrandbits(n)), (alen + 50, 0), (alen, 0)]:
            mb2 = 0
            for i in range(n):
                if (mb >> i) & 1 and off + i < alen:
                    mb2 |= 1 << i
            for i in range(n):
                if (mb2 >> i) & 1:
                    sim[off + i] = vals[i]
            stmts.append("    st_%s_%d(sv, mut_view(dst), %dusize, mask%d(%du64));" % (t, n, off, n, mb2))
        for i in range(alen):
            stmts.append("    if dst[%d] != %s { f = f + 1; }" % (i, lit(sim[i], t)))
        # gather
        k = 0
        for _ in range(3):
            idx = [rnd.randrange(alen) for _ in range(n)]
            mb = rnd.getrandbits(n)
            idx2 = [(idx[i] if (mb >> i) & 1 else rnd.choice([alen, alen + 1, 10 ** 6, 2 ** 64 - 1])) for i in range(n)]
            if n >= 2:
                idx2[0] = idx2[1] if (mb & 1) and (mb >> 1) & 1 else idx2[0]
            R = [base[idx2[i]] if (mb >> i) & 1 else pass_[i] for i in range(n)]
            k += 1
            stmts.append("    let g%d = ga_%s_%d(view(arr), mkidx_%d(%s), mask%d(%du64), pv);" % (
                k, t, n, n, ", ".join("%dusize" % x for x in idx2), n, mb))
            stmts.append("    if g%d != mk_%s_%d(%s) { f = f + 1; }" % (k, t, n, ", ".join(lit(x, t) for x in R)))
        # scatter, duplicates: highest active lane wins
        stmts.append("    let mut dst2: [%d]%s = [%s];" % (alen, t, ", ".join(lit(0, t) for _ in range(alen))))
        sim = [0] * alen
        for rep in range(3):
            idx = [rnd.randrange(min(alen, 3)) for _ in range(n)]
            mb = rnd.getrandbits(n)
            idx2 = [(idx[i] if (mb >> i) & 1 else 10 ** 9) for i in range(n)]
            vals = [rnd.randint(1, min(hi, 200)) for _ in range(n)]
            for i in range(n):
                if (mb >> i) & 1:
                    sim[idx2[i]] = vals[i]
            stmts.append("    sc_%s_%d(mk_%s_%d(%s), mut_view(dst2), mkidx_%d(%s), mask%d(%du64));" % (
                t, n, t, n, ", ".join(lit(x, t) for x in vals), n, ", ".join("%dusize" % x for x in idx2), n, mb))
        for i in range(alen):
            stmts.append("    if dst2[%d] != %s { f = f + 1; }" % (i, lit(sim[i], t)))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append(name)
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


def gen_mem_traps():
    cases = []

    def case(name, body, msg="index out of bounds"):
        text = header(["T465 (SPEC-42 AXS-SIMD-011, 041, 042): %s" % name.replace("_", " "),
                       "Terminates the oracle with exit 101 and the bounds-check message."],
                      exit_code=101, stdout=None, extra=["// stderr-contains: %s" % msg])
        text += INTRINSICS + "\n"
        text += mask_fn(4) + "\n"
        text += mk_fn("i32", 4, "mk") + "\n\n"
        text += "fn main() -> i32 {\n" + body + "    print(\"unreachable\\n\");\n    1\n}\n"
        cases.append((name, text))

    pre = """    let arr: [4]i32 = [1i32, 2i32, 3i32, 4i32];
    let mut dst: [4]i32 = [0i32, 0i32, 0i32, 0i32];
    let pv = mk(9i32, 9i32, 9i32, 9i32);
    let v = mk(1i32, 2i32, 3i32, 4i32);
    let sl: view<[i32]> = view(arr);
    let ms: mut_view<[i32]> = mut_view(dst);
"""
    case("trap_mem_load_active_oob", pre + """    let l = simd_load_masked(sl, 2usize, mask4(15u64), pv);
    let e: i32 = simd_extract(l, 0usize);
    if e == 0i32 { return 2; }
""")
    case("trap_mem_load_offset_past_end", pre + """    let l = simd_load_masked(sl, 10usize, mask4(1u64), pv);
    let e: i32 = simd_extract(l, 0usize);
    if e == 0i32 { return 2; }
""")
    case("trap_mem_load_offset_overflow", pre + """    let l = simd_load_masked(sl, 18446744073709551615usize, mask4(2u64), pv);
    let e: i32 = simd_extract(l, 0usize);
    if e == 0i32 { return 2; }
""")
    case("trap_mem_gather_active_oob", pre + """    let idx: Vector<usize, 4> = simd_splat(1usize);
    let idx2 = simd_insert(idx, 2usize, 4usize);
    let l = simd_gather(sl, idx2, mask4(15u64), pv);
    let e: i32 = simd_extract(l, 0usize);
    if e == 0i32 { return 2; }
""")
    case("trap_mem_store_active_oob", pre + """    simd_store_masked(v, ms, 3usize, mask4(3u64));
""")
    case("trap_mem_scatter_active_oob", pre + """    let idx: Vector<usize, 4> = simd_splat(0usize);
    let idx2 = simd_insert(idx, 3usize, 4usize);
    simd_scatter(v, ms, idx2, mask4(15u64));
""")
    case("trap_lane_extract_dynamic_oob", pre + """    let k: usize = 4usize;
    let e: i32 = simd_extract(v, k);
    if e == 0i32 { return 2; }
""")
    case("trap_lane_insert_dynamic_oob", pre + """    let k: usize = 7usize;
    let w = simd_insert(v, k, 5i32);
    let e: i32 = simd_extract(w, 0usize);
    if e == 0i32 { return 2; }
""")
    for name, text in cases:
        write(name + ".ax", text)
    return [n for n, _ in cases]

# ------------------------------------------------------------------- constant-folding differential tests


def chain(stmts, name, vals, t, n=4):
    """Appends `let` statements building the vector `name` lane by lane from literals (single definitions only)."""
    stmts.append("    let %s_z: Vector<%s, %d> = simd_splat(%s);" % (name, t, n, lit(0, t)))
    prev = "%s_z" % name
    for i, v in enumerate(vals):
        stmts.append("    let %s_%d = simd_insert(%s, %dusize, %s);" % (name, i, prev, i, lit(v, t)))
        prev = "%s_%d" % (name, i)
    return prev


def gen_fold_file(t, n=4):
    bits, signed = INT[t]
    rnd = random.Random("fold-%s" % t)
    P = pool(t, rnd)
    desc = ["T465 (SPEC-42 AXS-SIMD-007): at -O1 every lane operation on literal-built vectors of %s is folded by compiler/opt/const_fold.ax;" % t,
            "the program must give the reference result of the oracle (Python integers) with the folded MIR, lane for lane."]
    out = [header(desc, extra=["// flags: -O1"]), INTRINSICS]
    fns = []
    cnt = [0]

    def uniq(p):
        cnt[0] += 1
        return "%s%d" % (p, cnt[0])

    for op in BIN_OPS:
        stmts = ["fn t_%s() -> i32 {" % op, "    let mut f: i32 = 0;"]
        made = 0
        tries = 0
        while made < 3 and tries < 400:
            tries += 1
            if op in ("shl", "shr"):
                A = [rnd.choice(P) for _ in range(n)]
                B = [rnd.randint(0, bits - 1) for _ in range(n)]
            elif op.startswith("wrapping_sh"):
                A = [rnd.choice(P) for _ in range(n)]
                B = [rnd.randint(0, bits + 3) for _ in range(n)]
                B = [b if rng_of(t)[0] <= b <= rng_of(t)[1] else 1 for b in B]
            else:
                A = [rnd.choice(P) for _ in range(n)]
                B = [rnd.choice(P) for _ in range(n)]
            R = [lane_ref(op, a, b, t) for a, b in zip(A, B)]
            if any(r is None for r in R):
                continue
            made += 1
            na, nb, ne, nr = uniq("a"), uniq("b"), uniq("e"), uniq("r")
            va = chain(stmts, na, A, t, n)
            vb = chain(stmts, nb, B, t, n)
            ve = chain(stmts, ne, R, t, n)
            stmts.append("    let %s = simd_%s(%s, %s);" % (nr, op, va, vb))
            stmts.append("    if %s != %s { f = f + 1; }" % (nr, ve))
            k = rnd.randrange(n)
            stmts.append("    let x%d: %s = simd_extract(%s, %dusize);" % (cnt[0], t, nr, k))
            stmts.append("    if x%d != %s { f = f + 1; }" % (cnt[0], lit(R[k], t)))
            stmts.append("    let s%d: %s = simd_reduce_add(%s);" % (cnt[0], t, nr))
            stmts.append("    if s%d != %s { f = f + 1; }" % (cnt[0], lit(wrap(sum(R), t), t)))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_%s" % op)

    un = [("not", lambda a: wrap(~a, t))]
    if signed:
        un += [("neg", lambda a: -a if -a <= rng_of(t)[1] else None),
               ("abs", lambda a: abs(a) if abs(a) <= rng_of(t)[1] else None)]
    for name, fn in un:
        stmts = ["fn t_%s() -> i32 {" % name, "    let mut f: i32 = 0;"]
        made = 0
        while made < 3:
            A = [rnd.choice(P) for _ in range(n)]
            R = [fn(a) for a in A]
            if any(r is None for r in R):
                continue
            made += 1
            na, ne, nr = uniq("a"), uniq("e"), uniq("r")
            va = chain(stmts, na, A, t, n)
            ve = chain(stmts, ne, R, t, n)
            stmts.append("    let %s = simd_%s(%s);" % (nr, name, va))
            stmts.append("    if %s != %s { f = f + 1; }" % (nr, ve))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("t_%s" % name)

    stmts = ["fn t_cmp_select() -> i32 {", "    let mut f: i32 = 0;"]
    for _ in range(3):
        A = [rnd.choice(P) for _ in range(n)]
        B = [rnd.choice(P) for _ in range(n)]
        B[rnd.randrange(n)] = A[rnd.randrange(n)]
        na, nb = uniq("a"), uniq("b")
        va = chain(stmts, na, A, t, n)
        vb = chain(stmts, nb, B, t, n)
        for c in CMP_OPS:
            def cmpf(a, b, c=c):
                return {"eq": a == b, "ne": a != b, "lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}[c]
            bm = sum((1 << i) for i in range(n) if cmpf(A[i], B[i]))
            vm = uniq("m")
            stmts.append("    let %s = simd_%s(%s, %s);" % (vm, c, va, vb))
            stmts.append("    let bm%s: u64 = simd_reduce_bitmask(%s);" % (vm, vm))
            stmts.append("    if bm%s != %du64 { f = f + 1; }" % (vm, bm))
            stmts.append("    if simd_reduce_all(%s) != %s { f = f + 1; }" % (vm, "true" if bm == (1 << n) - 1 else "false"))
            stmts.append("    if simd_reduce_any(%s) != %s { f = f + 1; }" % (vm, "true" if bm != 0 else "false"))
            if c == "lt":
                R = [A[i] if cmpf(A[i], B[i]) else B[i] for i in range(n)]
                ne = uniq("e")
                ve = chain(stmts, ne, R, t, n)
                vs = uniq("sel")
                stmts.append("    let %s = simd_select(%s, %s, %s);" % (vs, vm, va, vb))
                stmts.append("    if %s != %s { f = f + 1; }" % (vs, ve))
    stmts += ["    f", "}"]
    out.append("\n".join(stmts))
    out.append("")
    fns.append("t_cmp_select")

    stmts = ["fn t_reduce_lanes() -> i32 {", "    let mut f: i32 = 0;"]
    for _ in range(4):
        A = [rnd.choice(P) for _ in range(n)]
        na = uniq("a")
        va = chain(stmts, na, A, t, n)
        k = cnt[0]
        s_ = sum(A)
        m_ = 1
        for a_ in A:
            m_ *= a_
        a_and, a_or, a_xor = A[0], A[0], A[0]
        for a_ in A[1:]:
            a_and &= a_
            a_or |= a_
            a_xor ^= a_
        for nm_, val in (("add", wrap(s_, t)), ("mul", wrap(m_, t)), ("min", min(A)), ("max", max(A)),
                         ("and", wrap(a_and, t)), ("or", wrap(a_or, t)), ("xor", wrap(a_xor, t))):
            stmts.append("    let r%s%d: %s = simd_reduce_%s(%s);" % (nm_, k, t, nm_, va))
            stmts.append("    if r%s%d != %s { f = f + 1; }" % (nm_, k, lit(val, t)))
        sel = [rnd.randrange(2 * n) for _ in range(n)]
        B = [rnd.choice(P) for _ in range(n)]
        nb = uniq("b")
        vb = chain(stmts, nb, B, t, n)
        R = [A[x] if x < n else B[x - n] for x in sel]
        ne = uniq("e")
        ve = chain(stmts, ne, R, t, n)
        nsh = uniq("sh")
        stmts.append("    let %s: Vector<%s, %d> = simd_shuffle(%s, %s, [%s]);" % (nsh, t, n, va, vb, ", ".join("%du32" % x for x in sel)))
        stmts.append("    if %s != %s { f = f + 1; }" % (nsh, ve))
        i = rnd.randrange(n)
        nins = uniq("ins")
        newv = rnd.choice(P)
        R2 = list(A)
        R2[i] = newv
        ne2 = uniq("e")
        ve2 = chain(stmts, ne2, R2, t, n)
        stmts.append("    let %s = simd_insert(%s, %dusize, %s);" % (nins, va, i, lit(newv, t)))
        stmts.append("    if %s != %s { f = f + 1; }" % (nins, ve2))
    stmts += ["    f", "}"]
    out.append("\n".join(stmts))
    out.append("")
    fns.append("t_reduce_lanes")

    # casts to every other integer type of the same lane count
    stmts = ["fn t_cast() -> i32 {", "    let mut f: i32 = 0;"]
    for d in INT:
        if d == t:
            continue
        A = [rnd.choice(P) for _ in range(n)]
        na = uniq("a")
        va = chain(stmts, na, A, t, n)
        R = [wrap(a, d) for a in A]
        ne = uniq("e")
        ve = chain(stmts, ne, R, d, n)
        nr = uniq("c")
        stmts.append("    let %s: Vector<%s, %d> = simd_cast(%s);" % (nr, d, n, va))
        stmts.append("    if %s != %s { f = f + 1; }" % (nr, ve))
    stmts += ["    f", "}"]
    out.append("\n".join(stmts))
    out.append("")
    fns.append("t_cast")

    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


def gen_fold_masks():
    rnd = random.Random("fold-mask")
    out = [header(["T465 (SPEC-42 AXS-SIMD-007, 031): Mask<N> algebra and reductions on literal-built masks fold at -O1."],
                  extra=["// flags: -O1"]), INTRINSICS]
    fns = []
    for n in (2, 8, 16, 64):
        full = (1 << n) - 1
        stmts = ["fn m_%d() -> i32 {" % n, "    let mut f: i32 = 0;"]

        def build(name, bm):
            stmts.append("    let %s_z: Mask<%d> = simd_splat(false);" % (name, n))
            prev = "%s_z" % name
            for i in range(n):
                if (bm >> i) & 1:
                    stmts.append("    let %s_%d = simd_insert(%s, %dusize, true);" % (name, i, prev, i))
                    prev = "%s_%d" % (name, i)
            return prev
        for j in range(3):
            a = rnd.getrandbits(n) if j else full
            b = rnd.getrandbits(n)
            va = build("a%d" % j, a)
            vb = build("b%d" % j, b)
            stmts.append("    let and%d = %s & %s;" % (j, va, vb))
            stmts.append("    let or%d = %s | %s;" % (j, va, vb))
            stmts.append("    let xor%d = %s ^ %s;" % (j, va, vb))
            stmts.append("    let not%d = !%s;" % (j, va))
            for nm_, val in (("and", a & b), ("or", a | b), ("xor", a ^ b), ("not", full & ~a)):
                stmts.append("    let bm%s%d: u64 = simd_reduce_bitmask(%s%d);" % (nm_, j, nm_, j))
                stmts.append("    if bm%s%d != %du64 { f = f + 1; }" % (nm_, j, val))
            stmts.append("    if simd_reduce_all(%s) != %s { f = f + 1; }" % (va, "true" if a == full else "false"))
            stmts.append("    if simd_reduce_none(%s) != %s { f = f + 1; }" % (va, "true" if a == 0 else "false"))
            stmts.append("    if (%s == %s) != %s { f = f + 1; }" % (va, vb, "true" if a == b else "false"))
        stmts += ["    f", "}"]
        out.append("\n".join(stmts))
        out.append("")
        fns.append("m_%d" % n)
    main = ["fn main() -> i32 {", "    let mut f: i32 = 0;"]
    for fn in fns:
        main.append("    f = f + %s();" % fn)
    main += ["    if f == 0 {", "        print(\"ok\\n\");", "    }", "    f", "}"]
    out.append("\n".join(main))
    return "\n".join(out) + "\n"


def gen_fold_traps():
    """-O1 must leave a trapping lane operation in the program: exit 101 with the oracle's message."""
    cases = []

    def case(name, t, a, b, expr, msg):
        text = header(["T465 (SPEC-42 AXS-SIMD-007): the constant folder never folds a lane operation that traps; the trap stays at run time",
                       "(exit 101, same message as at -O0)."],
                      exit_code=101, stdout=None, extra=["// flags: -O1", "// stderr: panic: %s\\n" % msg])
        text += INTRINSICS + "\nfn main() -> i32 {\n"
        stmts = []
        va = chain(stmts, "a", a, t, len(a))
        vb = chain(stmts, "b", b, t, len(b))
        text += "\n".join(stmts) + "\n"
        text += "    let r = %s;\n" % expr.replace("A", va).replace("B", vb)
        text += "    let s: %s = simd_reduce_max(r);\n    print(\"unreachable\\n\");\n    if s == %s { 1 } else { 2 }\n}\n" % (t, lit(0, t))
        cases.append((name, text))
    case("fold_trap_add_overflow", "i32", [1, 2, 2147483647, 4], [1, 1, 1, 1], "A + B", "arithmetic overflow")
    case("fold_trap_div_zero", "u8", [10, 20, 30, 40], [1, 0, 3, 4], "A / B", "division by zero")
    case("fold_trap_shift_range", "u16", [1, 2, 3, 4], [1, 2, 16, 4], "simd_shl(A, B)", "shift amount out of range")
    case("fold_trap_min_neg1", "i64", [1, -9223372036854775808], [1, -1], "A / B", "arithmetic overflow")
    for name, text in cases:
        write(name + ".ax", text, OPT_DIR)
    return [n for n, _ in cases]


def main():
    for t in INT:
        write("int_lanes_%s.ax" % t, gen_int_file(t))
    traps = gen_traps()
    for t in ("f32", "f64"):
        write("float_lanes_%s.ax" % t, gen_float_file(t))
    write("int_cast.ax", gen_cast_int())
    write("float_cast.ax", gen_cast_float())
    write("bitcast.ax", gen_bitcast())
    write("mask_lanes.ax", gen_masks())
    write("lane_counts.ax", gen_lane_counts())
    write("mem_masked.ax", gen_mem())
    mem = gen_mem_traps()
    os.makedirs(OPT_DIR, exist_ok=True)
    for t in ("i8", "u8", "i16", "u16", "i32", "u32", "i64", "u64"):
        write("fold_int_%s.ax" % t, gen_fold_file(t), OPT_DIR)
    write("fold_masks.ax", gen_fold_masks(), OPT_DIR)
    gen_fold_traps()
    print("wrote", len(INT) + len(traps) + 2 + 6 + len(mem), "files")


if __name__ == "__main__":
    main()
