#!/usr/bin/env python3
"""QA (T465 gate) generator: agreement of the two integer lane kernels (compiler/interp/interp.ax at -O0 and
compiler/opt/const_fold.ax at -O1) on the cross product of 16 boundary values per type, against a Python
two's-complement reference (independent of the compiler).

For every type T in {i8, u8, i16} and every binary operation the vectors are A_k (lane i = V[(i + k) % 16]) and
B_k = splat(V[k]), so every ordered pair (V[x], V[y]) is exercised in every operation. A (op, k) combination in which
some lane would trap is skipped (traps are covered by trap_*.ax / fold_trap_*.ax). The result vector is checked by
two order-insensitive checksums (wrapping lane sum and lane xor, both compared with Python constants) so a single
wrong lane is always detected. Writes qa_kernel_<T>.ax (-O0 oracle) here and qa_kernel_<T>_o1.ax (-O1 folded) into
tests/opt/simd_const. Usage: python qa_gen_kernel_agreement.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_simd_interp as g  # noqa: E402  (only for the shared intrinsic declarations)

N = 16
TYPES = {
    "i8": (8, True, [-128, -127, -64, -3, -2, -1, 0, 1, 2, 3, 7, 8, 9, 63, 126, 127]),
    "u8": (8, False, [0, 1, 2, 3, 7, 8, 9, 15, 16, 63, 64, 127, 128, 129, 254, 255]),
    "i16": (16, True, [-32768, -32767, -256, -129, -128, -2, -1, 0, 1, 2, 127, 128, 255, 256, 32766, 32767]),
}


def lit(t, bits, signed, v):
    if signed:
        if v >= 0:
            return "%d%s" % (v, t)
        lo = -(1 << (bits - 1))
        if v == lo:
            # `-128i8` / nested `(0 - 127) - 1` are not resolved by the scalar folder; a cast of the unsigned image is
            return "(%du%d as %s)" % (1 << (bits - 1), bits, t)
        return "(0%s - %d%s)" % (t, -v, t)
    return "%d%s" % (v, t)


def wrap(v, bits, signed):
    v &= (1 << bits) - 1
    if signed and v >> (bits - 1):
        v -= 1 << bits
    return v


def rng(bits, signed):
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)


def tdiv(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def trem(a, b):
    return a - tdiv(a, b) * b


def binops(bits, signed):
    lo, hi = rng(bits, signed)

    def checked(f):
        return lambda a, b: (lambda r: r if lo <= r <= hi else None)(f(a, b))

    def sat(f):
        return lambda a, b: max(lo, min(hi, f(a, b)))

    def div(a, b):
        if b == 0 or (signed and a == lo and b == -1):
            return None
        return tdiv(a, b)

    def rem(a, b):
        if b == 0 or (signed and a == lo and b == -1):
            return None
        return trem(a, b)

    def shl_c(a, b):
        return None if b < 0 or b >= bits else wrap(a << b, bits, signed)

    def shr_c(a, b):
        return None if b < 0 or b >= bits else a >> b

    return {
        "simd_add": checked(lambda a, b: a + b),
        "simd_sub": checked(lambda a, b: a - b),
        "simd_mul": checked(lambda a, b: a * b),
        "simd_div": div,
        "simd_rem": rem,
        "simd_wrapping_add": lambda a, b: wrap(a + b, bits, signed),
        "simd_wrapping_sub": lambda a, b: wrap(a - b, bits, signed),
        "simd_wrapping_mul": lambda a, b: wrap(a * b, bits, signed),
        "simd_saturating_add": sat(lambda a, b: a + b),
        "simd_saturating_sub": sat(lambda a, b: a - b),
        "simd_saturating_mul": sat(lambda a, b: a * b),
        "simd_bitand": lambda a, b: wrap(a & b, bits, signed),
        "simd_bitor": lambda a, b: wrap(a | b, bits, signed),
        "simd_bitxor": lambda a, b: wrap(a ^ b, bits, signed),
        "simd_min": lambda a, b: min(a, b),
        "simd_max": lambda a, b: max(a, b),
        "simd_shl": shl_c,
        "simd_shr": shr_c,
        "simd_wrapping_shl": lambda a, b: wrap(a << (b & (bits - 1)), bits, signed),
        "simd_wrapping_shr": lambda a, b: a >> (b & (bits - 1)),
    }


CMPS = {
    "simd_eq": lambda a, b: a == b,
    "simd_ne": lambda a, b: a != b,
    "simd_lt": lambda a, b: a < b,
    "simd_le": lambda a, b: a <= b,
    "simd_gt": lambda a, b: a > b,
    "simd_ge": lambda a, b: a >= b,
}


def gen(t, bits, signed, vals, o1):
    out = []
    flags = "// flags: -O1\n" if o1 else ""
    out.append("// test: run\n// exit: 0\n// stdout: ok\\n\n// native-after: T472\n// timeout: 600\n" + flags)
    out.append("// QA T465: integer lane kernel agreement (%s) on all %d x %d boundary pairs, %s; reference = Python ints."
               % (t, N, N, "-O1 constant folding (const_fold.ax)" if o1 else "-O0 oracle (interp.ax)"))
    out.append("")
    out.append(g.INTRINSICS)
    V = "Vector<%s, %d>" % (t, N)
    L = lambda v: lit(t, bits, signed, v)
    out.append("fn main() -> i32 {")
    out.append("    let mut f: i32 = 0;")
    for k in range(N):
        out.append("    let a%d_z: %s = simd_splat(0%s);" % (k, V, t))
        prev = "a%d_z" % k
        for i in range(N):
            out.append("    let a%d_%d = simd_insert(%s, %dusize, %s);" % (k, i, prev, i, L(vals[(i + k) % N])))
            prev = "a%d_%d" % (k, i)
        out.append("    let a%d = %s;" % (k, prev))
        out.append("    let b%d: %s = simd_splat(%s);" % (k, V, L(vals[k])))
    ops = binops(bits, signed)
    n = 0

    def check(res_vals, expr):
        nonlocal n
        n += 1
        s = wrap(sum(res_vals), bits, signed)
        x = 0
        for r in res_vals:
            x ^= r & ((1 << bits) - 1)
        x = wrap(x, bits, signed)
        out.append("    let r%d = %s;" % (n, expr))
        out.append("    let s%d: %s = simd_reduce_add(r%d);" % (n, t, n))
        out.append("    if s%d != %s { f = f + 1; }" % (n, L(s)))
        out.append("    let x%d: %s = simd_reduce_xor(r%d);" % (n, t, n))
        out.append("    if x%d != %s { f = f + 1; }" % (n, L(x)))

    for name, fn in ops.items():
        for k in range(N):
            res = [fn(vals[(i + k) % N], vals[k]) for i in range(N)]
            if any(r is None for r in res):
                continue
            check(res, "%s(a%d, b%d)" % (name, k, k))
    # the same with the operands swapped (splat on the left)
    for name, fn in ops.items():
        for k in range(N):
            res = [fn(vals[k], vals[(i + k) % N]) for i in range(N)]
            if any(r is None for r in res):
                continue
            check(res, "%s(b%d, a%d)" % (name, k, k))
    for name, fn in CMPS.items():
        for k in range(N):
            bits_v = 0
            for i in range(N):
                if fn(vals[(i + k) % N], vals[k]):
                    bits_v |= 1 << i
            n += 1
            out.append("    let m%d: Mask<%d> = %s(a%d, b%d);" % (n, N, name, k, k))
            out.append("    let mb%d: u64 = simd_reduce_bitmask(m%d);" % (n, n))
            out.append("    if mb%d != %du64 { f = f + 1; }" % (n, bits_v))
    # unary + select + reductions on every rotation
    lo, hi = rng(bits, signed)
    for k in range(N):
        row = [vals[(i + k) % N] for i in range(N)]
        check([wrap(~v, bits, signed) for v in row], "simd_not(a%d)" % k)
        if signed and lo not in row:
            check([abs(v) for v in row], "simd_abs(a%d)" % k)
        if signed and lo not in row:
            check([-v for v in row], "simd_neg(a%d)" % k)
        sel_bits = [1 if (row[i] < vals[k]) else 0 for i in range(N)]
        res = [row[i] if sel_bits[i] else vals[k] for i in range(N)]
        n += 1
        out.append("    let sm%d: Mask<%d> = simd_lt(a%d, b%d);" % (n, N, k, k))
        check(res, "simd_select(sm%d, a%d, b%d)" % (n, k, k))
        # horizontal integer reductions
        pm = 1
        for v in row:
            pm = wrap(pm * v, bits, signed)
        andv = row[0]
        orv = row[0]
        for v in row[1:]:
            andv &= v
            orv |= v
        for nm, val in (
            ("simd_reduce_add", wrap(sum(row), bits, signed)),
            ("simd_reduce_mul", pm),
            ("simd_reduce_min", min(row)),
            ("simd_reduce_max", max(row)),
            ("simd_reduce_and", wrap(andv, bits, signed)),
            ("simd_reduce_or", wrap(orv, bits, signed)),
        ):
            n += 1
            out.append("    let q%d: %s = %s(a%d);" % (n, t, nm, k))
            out.append("    if q%d != %s { f = f + 1; }" % (n, L(val)))
    out.append("    if f == 0 {")
    out.append("        print(\"ok\\n\");")
    out.append("    }")
    out.append("    f")
    out.append("}")
    return "\n".join(out) + "\n"


MEM_BODY = """
fn mask8(bits: u64) -> Mask<8> {
    let mut m: Mask<8> = simd_splat(false);
    let mut i: usize = 0usize;
    while i < 8usize {
        if ((bits >> (i as u64)) & 1u64) != 0u64 {
            m = simd_insert(m, i, true);
        }
        i = i + 1usize;
    }
    m
}

fn iota(base: i32) -> Vector<i32, 8> {
    let mut v: Vector<i32, 8> = simd_splat(0i32);
    let mut i: usize = 0usize;
    while i < 8usize {
        v = simd_insert(v, i, base + (i as i32));
        i = i + 1usize;
    }
    v
}

fn ld(s: view<[i32]>, off: usize, m: Mask<8>, p: Vector<i32, 8>) -> Vector<i32, 8> {
    simd_load_masked(s, off, m, p)
}

fn st(v: Vector<i32, 8>, d: mut_view<[i32]>, off: usize, m: Mask<8>) {
    simd_store_masked(v, d, off, m);
}

fn ga(s: view<[i32]>, idx: Vector<usize, 8>, m: Mask<8>, p: Vector<i32, 8>) -> Vector<i32, 8> {
    simd_gather(s, idx, m, p)
}

fn sc(v: Vector<i32, 8>, d: mut_view<[i32]>, idx: Vector<usize, 8>, m: Mask<8>) {
    simd_scatter(v, d, idx, m);
}

fn lane(v: Vector<i32, 8>, i: usize) -> i32 {
    let x: i32 = simd_extract(v, i);
    x
}

fn main() -> i32 {
    let mut f: i32 = 0;
    let pv = iota(100i32);
    let all_max: Vector<usize, 8> = simd_splat(18446744073709551615usize);
    // 1. an empty slice: no lane is active, so nothing is accessed (even at offset 0, a huge offset, usize::MAX indices)
    let mut empty: [0]i32 = [];
    let l0 = ld(view(empty), 0usize, mask8(0u64), pv);
    if l0 != pv { f = f + 1; }
    let l1 = ld(view(empty), 18446744073709551615usize, mask8(0u64), pv);
    if l1 != pv { f = f + 1; }
    st(iota(1i32), mut_view(empty), 0usize, mask8(0u64));
    st(iota(1i32), mut_view(empty), 18446744073709551615usize, mask8(0u64));
    let g0 = ga(view(empty), all_max, mask8(0u64), pv);
    if g0 != pv { f = f + 1; }
    sc(iota(1i32), mut_view(empty), all_max, mask8(0u64));
    // 2. exact fit at the end of a slice of 8: off + active lanes == len
    let mut arr: [8]i32 = [10i32, 11i32, 12i32, 13i32, 14i32, 15i32, 16i32, 17i32];
    let e1 = ld(view(arr), 4usize, mask8(15u64), pv);
    if lane(e1, 0usize) != 14i32 { f = f + 1; }
    if lane(e1, 3usize) != 17i32 { f = f + 1; }
    if lane(e1, 4usize) != 104i32 { f = f + 1; }
    // lane 3 is the last active one: index 5 + 2 == 7 == len - 1; the inactive lanes 3..7 would be out of bounds
    let e2 = ld(view(arr), 5usize, mask8(7u64), pv);
    if lane(e2, 2usize) != 17i32 { f = f + 1; }
    if lane(e2, 3usize) != 103i32 { f = f + 1; }
    // off == len with an empty mask is legal
    let e3 = ld(view(arr), 8usize, mask8(0u64), pv);
    if e3 != pv { f = f + 1; }
    st(iota(50i32), mut_view(arr), 5usize, mask8(7u64));
    if arr[4] != 14i32 { f = f + 1; }
    if arr[5] != 50i32 { f = f + 1; }
    if arr[6] != 51i32 { f = f + 1; }
    if arr[7] != 52i32 { f = f + 1; }
    // a scatter in which an inactive lane has an out-of-range index and an active lane aliases lane 0
    let mut idx: Vector<usize, 8> = simd_splat(0usize);
    idx = simd_insert(idx, 1usize, 18446744073709551615usize);
    idx = simd_insert(idx, 2usize, 3usize);
    idx = simd_insert(idx, 3usize, 3usize);
    sc(iota(70i32), mut_view(arr), idx, mask8(13u64));
    // active lanes 0 (idx 0), 2 (idx 3), 3 (idx 3): the highest lane (3) wins index 3
    if arr[0] != 70i32 { f = f + 1; }
    if arr[3] != 73i32 { f = f + 1; }
    if arr[1] != 11i32 { f = f + 1; }
    if f == 0 {
        print("ok\\n");
    }
    f
}
"""


def gen_mem_edges():
    head = ["// test: run", "// exit: 0", "// stdout: ok\\n", "// native-after: T472", "// timeout: 120", "",
            "// QA T465: masked load / store / gather / scatter edges: empty slice, exact fit, offset == len,",
            "// usize::MAX indices on inactive lanes.", ""]
    text = chr(10).join(head) + chr(10) + g.INTRINSICS + MEM_BODY
    g.write("qa_mem_edges.ax", text, HERE)




def main():
    opt_dir = os.path.join(HERE, "..", "..", "opt", "simd_const")
    for t, (bits, signed, vals) in TYPES.items():
        g.write("qa_kernel_%s.ax" % t, gen(t, bits, signed, vals, False), HERE)
        g.write("qa_kernel_%s_o1.ax" % t, gen(t, bits, signed, vals, True), opt_dir)
    gen_mem_edges()


if __name__ == "__main__":
    main()
