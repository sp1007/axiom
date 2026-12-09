#!/usr/bin/env python3
"""T472a (ADR-0060 D1, SPEC-41 AXS-FLT-014 rule 3): generator of the run tests of this directory.

The expected result of every lane is computed here, independently of the compiler, as the IEEE 754 fusedMultiplyAdd
of the three operands (round-to-nearest-even): the exact rational a*b + c (Python `fractions`) rounded once to the
format, with the special cases of IEEE 754-2019 6.2 / 6.3 / 7.2 (NaN operands, inf * 0, inf - inf, the sign of an
exact zero, overflow). NaN lanes print `nan` (the payload is not specified).

The generated programs (static fixtures, written with LF line ends) are:
  baseline.ax      - f64x4 / f32x8 `simd_fma` and f64x2 / f32x4 `.fma()` (std.simd methods) in bodies without `fma`;
  avx2_nofma.ax    - the same corpus through `simd_fma` in `@target_feature("avx2")` bodies (YMM, no `fma`);
  freestanding_f64x2.ax - one baseline f64x2 fma in a `--profile freestanding` image (exit 42).
Every program also compares each lane with the scalar `f64.mul_add` / `f32.mul_add` (std.core.float) and prints
`scalar ok`.

Usage: python gen_fma_fallback.py            (rewrite the files)
       python gen_fma_fallback.py --check    (exit 1 when a file differs)
       python gen_fma_fallback.py --search N (count, among N random f32 lanes, those where the old T472 f32
                                              fallback - exact product in f64, add f64(c), round to f32 - differs
                                              from the single rounding; informational)
Python 3 standard library only.
"""

import os
import random
import struct
import sys
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))

FMT64 = {"mant": 53, "emin": -1074, "emax": 1023, "bits": 64}
FMT32 = {"mant": 24, "emin": -149, "emax": 127, "bits": 32}


def from_bits(bits, fmt):
    if fmt["bits"] == 64:
        return struct.unpack("<d", struct.pack("<Q", bits))[0]
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def to_bits(x, fmt):
    if fmt["bits"] == 64:
        return struct.unpack("<Q", struct.pack("<d", x))[0]
    return struct.unpack("<I", struct.pack("<f", x))[0]


def round_rat(x, fmt):
    """Round the non-zero rational x once to the format (RNE); returns a float (may be +-inf or a signed zero)."""
    neg = x < 0
    m = -x if neg else x
    e = m.numerator.bit_length() - m.denominator.bit_length()
    while F(2) ** e > m:
        e -= 1
    while F(2) ** (e + 1) <= m:
        e += 1
    q = max(e - (fmt["mant"] - 1), fmt["emin"])
    n = m / (F(2) ** q)
    fl = n.numerator // n.denominator
    r = n - fl
    if r > F(1, 2) or (r == F(1, 2) and fl % 2 == 1):
        fl += 1
    v = F(fl) * F(2) ** q
    maxf = (F(2) - F(2) ** (1 - fmt["mant"])) * F(2) ** fmt["emax"]
    if v > maxf:
        out = float("inf")
    elif v == 0:
        out = 0.0
    else:
        out = float(v)
    return -out if neg else out


def is_neg(x):
    return struct.pack("<d", x)[7] & 0x80 != 0


def fma_ref(a, b, c, fmt):
    """IEEE fusedMultiplyAdd(a, b, c) of three values of the format (as Python floats)."""
    if a != a or b != b or c != c:
        return float("nan")
    ainf, binf, cinf = a in (float("inf"), float("-inf")), b in (float("inf"), float("-inf")), \
        c in (float("inf"), float("-inf"))
    if (ainf and b == 0) or (binf and a == 0):
        return float("nan")
    pneg = is_neg(a) != is_neg(b)
    if ainf or binf:
        if cinf and is_neg(c) != pneg:
            return float("nan")
        return float("-inf") if pneg else float("inf")
    if cinf:
        return c
    exact = F(a) * F(b) + F(c)
    if exact == 0:
        if a == 0 or b == 0:
            if c == 0:
                return -0.0 if (pneg and is_neg(c)) else 0.0
        return 0.0
    out = round_rat(exact, fmt)
    if out == 0:
        return -0.0 if exact < 0 else 0.0
    return out


def lane_text(x, fmt):
    if x != x:
        return "nan"
    return "%0*x" % (fmt["bits"] // 4, to_bits(x, fmt))


P30 = 0x3FF0000000400000      # 1 + 2^-30
M30 = 0x3FEFFFFFFF800000      # 1 - 2^-30
INF64 = 0x7FF0000000000000
NAN64 = 0x7FF8000000000000


def b64(x):
    return to_bits(x, FMT64)


# (a, b, c) bit patterns, f64. Comments name the property each lane checks.
CASES64 = [
    (P30, M30, b64(-1.0)),                                  # cancellation: -2^-60 (mul + add gives 0)
    (b64(3.0), b64(0.1), b64(-0.3)),                         # cancellation: residual of 3 * 0.1 - 0.3
    (b64(0.1), b64(0.1), b64(-0.01)),                        # cancellation
    (P30, M30, b64(1.0)),                                   # 2 - 2^-60 rounds to 2 (no cancellation)
    (b64(1e308), b64(2.0), b64(-1.5e308)),                   # product overflows f64, fused result finite
    (b64(1e308), b64(10.0), b64(0.0)),                       # overflow to +inf
    (b64(-1e308), b64(10.0), b64(0.0)),                      # overflow to -inf
    (b64(2.0 ** -537), b64(2.0 ** -538), 0x0010000000000001),  # product 2^-1075 (subnormal/2), result normal
    (b64(1e-200), b64(-1e-200), b64(0.0)),                   # exact tiny negative: -0.0 (mul + add gives +0)
    (b64(-0.0), b64(5.0), b64(-0.0)),                        # -0 * 5 + -0 = -0
    (b64(0.0), b64(-1.0), b64(0.0)),                         # -0 + +0 = +0
    (INF64, b64(0.0), b64(1.0)),                             # inf * 0: NaN
    (NAN64, b64(1.0), b64(1.0)),                             # NaN operand
    (INF64, b64(2.0), 0xFFF0000000000000),                   # inf - inf: NaN
    (INF64, b64(2.0), b64(1.0)),                             # inf
    (b64(1e308), b64(10.0), 0xFFF0000000000000),             # finite overflowing product, c = -inf: -inf
]

P13 = 0x3F800400   # 1 + 2^-13
M13 = 0x3F7FF800   # 1 - 2^-13
INF32 = 0x7F800000
NAN32 = 0x7FC00000


def b32(x):
    return to_bits(x, FMT32)


def f32v(x):
    return from_bits(b32(x), FMT32)


CASES32 = [
    (P13, M13, b32(-1.0)),                                  # cancellation: -2^-26
    (0x37800001, 0x3F7FFFFE, 0x43800001),                    # double rounding: old f64-then-f32 gives 0x43800002
    (0xB7800001, 0x3F7FFFFE, 0xC3800001),                    # the same, negated
    (b32(3.0), b32(0.1), b32(-0.3)),                         # cancellation
    (b32(3e38), b32(10.0), b32(0.0)),                        # overflow to +inf
    (b32(-3e38), b32(10.0), b32(0.0)),                       # overflow to -inf
    (b32(3e38), b32(2.0), b32(-3e38)),                       # product overflows f32, fused result finite
    (b32(2.0 ** -75), b32(2.0 ** -75), 0x00800001),          # product 2^-150 (subnormal/2), result normal
    (b32(1e-30), b32(-1e-30), b32(0.0)),                     # exact tiny negative: -0.0
    (b32(-0.0), b32(5.0), b32(-0.0)),                        # -0
    (b32(0.0), b32(-1.0), b32(0.0)),                         # +0
    (INF32, b32(0.0), b32(1.0)),                             # NaN
    (NAN32, b32(1.0), b32(1.0)),                             # NaN
    (INF32, b32(2.0), 0xFF800000),                           # NaN
    (INF32, b32(2.0), b32(1.0)),                             # inf
    (b32(1.5), b32(2.0), b32(0.25)),                         # exact 3.25
]


def expected(cases, fmt):
    out = []
    for (a, b, c) in cases:
        r = fma_ref(from_bits(a, fmt), from_bits(b, fmt), from_bits(c, fmt), fmt)
        out.append(lane_text(r, fmt))
    return out


def old_f32_fallback(a, b, c):
    """T472 f32 fallback: exact product in f64, + f64(c) rounded to f64, then rounded to f32 (as a float)."""
    s64 = a * b + c        # Python floats are f64: a*b is exact (48 bits), the add rounds to f64
    if s64 != s64 or abs(s64) == float("inf") or s64 == 0:
        return s64
    return round_rat(F(s64), FMT32)


COMMON = """
fn hexd(d: u64) -> Str {
    if d == 0u64 { return "0" }
    if d == 1u64 { return "1" }
    if d == 2u64 { return "2" }
    if d == 3u64 { return "3" }
    if d == 4u64 { return "4" }
    if d == 5u64 { return "5" }
    if d == 6u64 { return "6" }
    if d == 7u64 { return "7" }
    if d == 8u64 { return "8" }
    if d == 9u64 { return "9" }
    if d == 10u64 { return "a" }
    if d == 11u64 { return "b" }
    if d == 12u64 { return "c" }
    if d == 13u64 { return "d" }
    if d == 14u64 { return "e" }
    "f"
}

fn put64(x: f64) {
    if x.is_nan() {
        print("nan")
        return
    }
    let bits = to_bits_f64(x)
    let mut i: u64 = 16u64
    while i > 0u64 {
        i = i - 1u64
        print(hexd((bits >> (i * 4u64)) & 15u64))
    }
}

fn put32(x: f32) {
    if x.is_nan() {
        print("nan")
        return
    }
    let bits = to_bits_f32(x) as u64
    let mut i: u64 = 8u64
    while i > 0u64 {
        i = i - 1u64
        print(hexd((bits >> (i * 4u64)) & 15u64))
    }
}

fn line(tag: Str, i: usize) {
    print(tag)
    print(" ")
    print(hexd(i as u64 / 10u64))
    print(hexd(i as u64 % 10u64))
    print(" ")
}

// Bitwise equality, NaN equal to NaN (the scalar and the vector path may give different NaN payloads).
fn same64(x: f64, y: f64) -> bool {
    if x.is_nan() { return y.is_nan() }
    to_bits_f64(x) == to_bits_f64(y)
}

fn same32(x: f32, y: f32) -> bool {
    if x.is_nan() { return y.is_nan() }
    to_bits_f32(x) == to_bits_f32(y)
}
"""


def arr(vals, suffix):
    return "[" + ", ".join("0x%X%s" % (v, suffix) for v in vals) + "]"


def stdout_lines(lines):
    return "".join("// stdout: %s\\n\n" % ln for ln in lines)


def program(kind):
    """kind: 'base' (no attribute) or 'avx2' (`@target_feature("avx2")`)."""
    attr = '@target_feature("avx2")\n' if kind == "avx2" else ""
    call = "unsafe { %s }" if kind == "avx2" else "%s"
    e64 = expected(CASES64, FMT64)
    e32 = expected(CASES32, FMT32)
    out = ["x4 %02d %s" % (i, t) for i, t in enumerate(e64)]
    out += ["x2 %02d %s" % (i, t) for i, t in enumerate(e64)]
    out += ["y8 %02d %s" % (i, t) for i, t in enumerate(e32)]
    out += ["y4 %02d %s" % (i, t) for i, t in enumerate(e32)]
    out += ["scalar ok"]
    title = {"base": "bodies without any `@target_feature` (baseline sse2)",
             "avx2": "`@target_feature(\"avx2\")` bodies (whole-YMM f64x4 / f32x8, no `fma`)"}[kind]
    hdr = ("// test: run\n// exit: 0\n// timeout: 300\n" + stdout_lines(out) +
           "// GENERATED by gen_fma_fallback.py (T472a). Do not edit by hand.\n"
           "//\n"
           "// T472a (ADR-0060 D1, SPEC-41 AXS-FLT-014 rule 3): `simd_fma` / `.fma()` on f64x4, f64x2, f32x8 and f32x4 in\n"
           "// %s is one rounding of the exact a*b + c in every mode (interp, native,\n"
           "// native -O1): the MIR builder lowers it to per-lane calls of std.core.float.fma_f64 / fma_f32. The expected\n"
           "// lanes come from the Python reference in gen_fma_fallback.py (IEEE fusedMultiplyAdd, RNE). Lanes: cancellation\n"
           "// (1+2^-30)(1-2^-30)-1 = -2^-60, overflow to +-inf and an overflowing product with a finite result, a product\n"
           "// below the subnormal range with a normal result, signed zeros, NaN / inf; f32 lane 1 is a case where the old\n"
           "// T472 f32 fallback (exact product in f64, add, round to f32) double-rounds to 0x43800002.\n\n" % title)
    src = hdr
    src += ("use std.io.print\nuse std.core.float.to_bits_f64\nuse std.core.float.from_bits_f64\n"
            "use std.core.float.to_bits_f32\nuse std.core.float.from_bits_f32\nuse std.simd.f64x4\nuse std.simd.f64x2\n"
            "use std.simd.f32x8\nuse std.simd.f32x4\nuse std.simd.simd_fma\n")
    src += COMMON
    src += "\n%sfn fma_x4(a: f64x4, b: f64x4, c: f64x4) -> f64x4 { simd_fma(a, b, c) }\n" % attr
    m2 = "a.fma(b, c)" if kind == "base" else "simd_fma(a, b, c)"
    src += "%sfn fma_x2(a: f64x2, b: f64x2, c: f64x2) -> f64x2 { %s }\n" % (attr, m2)
    src += "%sfn fma_y8(a: f32x8, b: f32x8, c: f32x8) -> f32x8 { simd_fma(a, b, c) }\n" % attr
    src += "%sfn fma_y4(a: f32x4, b: f32x4, c: f32x4) -> f32x4 { %s }\n" % (attr, m2)
    A64 = arr([c[0] for c in CASES64], "u64")
    B64 = arr([c[1] for c in CASES64], "u64")
    C64 = arr([c[2] for c in CASES64], "u64")
    A32 = arr([c[0] for c in CASES32], "u32")
    B32 = arr([c[1] for c in CASES32], "u32")
    C32 = arr([c[2] for c in CASES32], "u32")
    src += """
fn main() -> i32 {
    let a64: [16]u64 = %s
    let b64: [16]u64 = %s
    let c64: [16]u64 = %s
    let a32: [16]u32 = %s
    let b32: [16]u32 = %s
    let c32: [16]u32 = %s
    let mut r64: [16]f64 = [0.0f64; 16]
    let mut q64: [16]f64 = [0.0f64; 16]
    let mut r32: [16]f32 = [0.0f32; 16]
    let mut q32: [16]f32 = [0.0f32; 16]
    let mut k: usize = 0usize
    while k < 4usize {
        let o = k * 4usize
        let va = f64x4.from_array([from_bits_f64(a64[o]), from_bits_f64(a64[o + 1usize]), from_bits_f64(a64[o + 2usize]), from_bits_f64(a64[o + 3usize])])
        let vb = f64x4.from_array([from_bits_f64(b64[o]), from_bits_f64(b64[o + 1usize]), from_bits_f64(b64[o + 2usize]), from_bits_f64(b64[o + 3usize])])
        let vc = f64x4.from_array([from_bits_f64(c64[o]), from_bits_f64(c64[o + 1usize]), from_bits_f64(c64[o + 2usize]), from_bits_f64(c64[o + 3usize])])
        let vr = %s
        let mut j: usize = 0usize
        while j < 4usize {
            r64[o + j] = vr.extract(j)
            j = j + 1usize
        }
        k = k + 1usize
    }
    k = 0usize
    while k < 8usize {
        let o = k * 2usize
        let va = f64x2.from_array([from_bits_f64(a64[o]), from_bits_f64(a64[o + 1usize])])
        let vb = f64x2.from_array([from_bits_f64(b64[o]), from_bits_f64(b64[o + 1usize])])
        let vc = f64x2.from_array([from_bits_f64(c64[o]), from_bits_f64(c64[o + 1usize])])
        let vr = %s
        q64[o] = vr.extract(0usize)
        q64[o + 1usize] = vr.extract(1usize)
        k = k + 1usize
    }
    k = 0usize
    while k < 2usize {
        let o = k * 8usize
        let mut xa: [8]f32 = [0.0f32; 8]
        let mut xb: [8]f32 = [0.0f32; 8]
        let mut xc: [8]f32 = [0.0f32; 8]
        let mut j: usize = 0usize
        while j < 8usize {
            xa[j] = from_bits_f32(a32[o + j])
            xb[j] = from_bits_f32(b32[o + j])
            xc[j] = from_bits_f32(c32[o + j])
            j = j + 1usize
        }
        let va = f32x8.from_array(xa)
        let vb = f32x8.from_array(xb)
        let vc = f32x8.from_array(xc)
        let vr = %s
        j = 0usize
        while j < 8usize {
            r32[o + j] = vr.extract(j)
            j = j + 1usize
        }
        k = k + 1usize
    }
    k = 0usize
    while k < 4usize {
        let o = k * 4usize
        let va = f32x4.from_array([from_bits_f32(a32[o]), from_bits_f32(a32[o + 1usize]), from_bits_f32(a32[o + 2usize]), from_bits_f32(a32[o + 3usize])])
        let vb = f32x4.from_array([from_bits_f32(b32[o]), from_bits_f32(b32[o + 1usize]), from_bits_f32(b32[o + 2usize]), from_bits_f32(b32[o + 3usize])])
        let vc = f32x4.from_array([from_bits_f32(c32[o]), from_bits_f32(c32[o + 1usize]), from_bits_f32(c32[o + 2usize]), from_bits_f32(c32[o + 3usize])])
        let vr = %s
        let mut j: usize = 0usize
        while j < 4usize {
            q32[o + j] = vr.extract(j)
            j = j + 1usize
        }
        k = k + 1usize
    }
    let mut i: usize = 0usize
    while i < 16usize {
        line("x4", i)
        put64(r64[i])
        print("\\n")
        i = i + 1usize
    }
    i = 0usize
    while i < 16usize {
        line("x2", i)
        put64(q64[i])
        print("\\n")
        i = i + 1usize
    }
    i = 0usize
    while i < 16usize {
        line("y8", i)
        put32(r32[i])
        print("\\n")
        i = i + 1usize
    }
    i = 0usize
    while i < 16usize {
        line("y4", i)
        put32(q32[i])
        print("\\n")
        i = i + 1usize
    }
    // Every lane equals the scalar std.core.float fma (f64.mul_add / f32.mul_add) on the same inputs.
    let mut bad: i32 = 0i32
    i = 0usize
    while i < 16usize {
        let s64 = from_bits_f64(a64[i]).mul_add(from_bits_f64(b64[i]), from_bits_f64(c64[i]))
        if !same64(r64[i], s64) || !same64(q64[i], s64) {
            print("scalar MISMATCH f64 lane ")
            print(hexd(i as u64 / 10u64))
            print(hexd(i as u64 %% 10u64))
            print("\\n")
            bad = bad + 1i32
        }
        let s32 = from_bits_f32(a32[i]).mul_add(from_bits_f32(b32[i]), from_bits_f32(c32[i]))
        if !same32(r32[i], s32) || !same32(q32[i], s32) {
            print("scalar MISMATCH f32 lane ")
            print(hexd(i as u64 / 10u64))
            print(hexd(i as u64 %% 10u64))
            print("\\n")
            bad = bad + 1i32
        }
        i = i + 1usize
    }
    if bad == 0i32 {
        print("scalar ok\\n")
    }
    bad
}
""" % (A64, B64, C64, A32, B32, C32,
       call % "fma_x4(va, vb, vc)", call % "fma_x2(va, vb, vc)",
       call % "fma_y8(va, vb, vc)", call % "fma_y4(va, vb, vc)")
    return src


def freestanding():
    a, b, c = CASES64[0]
    a1, b1, c1 = CASES64[7]
    e0 = to_bits(fma_ref(from_bits(a, FMT64), from_bits(b, FMT64), from_bits(c, FMT64), FMT64), FMT64)
    e1 = to_bits(fma_ref(from_bits(a1, FMT64), from_bits(b1, FMT64), from_bits(c1, FMT64), FMT64), FMT64)
    return """// test: run
// modes: interp native
// flags: --profile freestanding
// exit: 42
// GENERATED by gen_fma_fallback.py (T472a). Do not edit by hand.
//
// T472a (ADR-0060 D1; T514a lesson): a freestanding image whose only fma is a baseline f64x2 `.fma()` links with no
// undefined symbol - the per-lane callee std.core.float.fma_f64 is a MIR fn constant, so the emission marker emits
// it - and computes the single-rounded lanes: (1+2^-30)(1-2^-30)-1 = -2^-60 (0x%016x) and a subnormal product
// with a normal result (0x%016x). Exit 42 only when both lanes are bit-exact.
module fr_fma_fallback

use std.core.float.to_bits_f64
use std.core.float.from_bits_f64
use std.simd.f64x2

fn fma2(a: f64x2, b: f64x2, c: f64x2) -> f64x2 { a.fma(b, c) }

@entry
pub fn _start() -> i32 {
    let va = f64x2.from_array([from_bits_f64(0x%XU64), from_bits_f64(0x%XU64)])
    let vb = f64x2.from_array([from_bits_f64(0x%XU64), from_bits_f64(0x%XU64)])
    let vc = f64x2.from_array([from_bits_f64(0x%XU64), from_bits_f64(0x%XU64)])
    let r = fma2(va, vb, vc)
    if to_bits_f64(r.extract(0usize)) != 0x%XU64 { return 1i32 }
    if to_bits_f64(r.extract(1usize)) != 0x%XU64 { return 2i32 }
    42i32
}
""".replace("U64", "u64") % (e0, e1, a, a1, b, b1, c, c1, e0, e1)


def freestanding_no_import():
    # Expected values, checked here: fma(1+2^-30, 1-2^-30, -1) = -2^-60 and fma(3, 0.1, -0.3) = 2^-55.
    assert fma_ref(1 + 2.0 ** -30, 1 - 2.0 ** -30, -1.0, FMT64) == -(2.0 ** -60)
    assert fma_ref(3.0, 0.1, -0.3, FMT64) == 2.0 ** -55
    return """// test: run
// modes: interp native
// flags: --profile freestanding
// exit: 42
// GENERATED by gen_fma_fallback.py (T472a). Do not edit by hand.
//
// T472a (ADR-0060 D1): the program imports nothing from std.core.float; `std.simd` itself loads it (`use
// std.core.float.fma_f64`), so the per-lane lowering of a baseline f64x2 `.fma()` finds its callee and the freestanding
// image links. Lanes: (1+2^-30)(1-2^-30)-1 = -2^-60 (mul + add gives 0) and 3 * 0.1 - 0.3 = 2^-55 (mul + add gives
// 0). The constants are exact powers of two written as quotients. Exit 42 only when both lanes are exact.
module fr_fma_fallback_no_import

use std.simd.f64x2

fn fma2(a: f64x2, b: f64x2, c: f64x2) -> f64x2 { a.fma(b, c) }

@entry
pub fn _start() -> i32 {
    let e30 = 1.0 / 1073741824.0
    let va = f64x2.from_array([1.0 + e30, 3.0])
    let vb = f64x2.from_array([1.0 - e30, 0.1])
    let vc = f64x2.from_array([-1.0, -0.3])
    let r = fma2(va, vb, vc)
    if r.extract(0usize) != -(1.0 / 1152921504606846976.0) { return 1i32 }
    if r.extract(1usize) != 1.0 / 36028797018963968.0 { return 2i32 }
    42i32
}
"""


def files():
    return {
        "baseline.ax": program("base"),
        "avx2_nofma.ax": program("avx2"),
        "freestanding_f64x2.ax": freestanding(),
        "freestanding_no_float_import.ax": freestanding_no_import(),
    }


def search(n):
    rng = random.Random(472)
    diff = 0
    for _ in range(n):
        vals = []
        for _k in range(3):
            while True:
                bits = rng.getrandbits(32)
                if (bits >> 23) & 0xFF != 0xFF:
                    break
            vals.append(from_bits(bits, FMT32))
        a, b, c = vals
        ref = fma_ref(a, b, c, FMT32)
        old = old_f32_fallback(a, b, c)
        if ref != ref or old != old:
            continue
        if to_bits(ref, FMT32) != to_bits(old, FMT32):
            diff += 1
    return diff


def main(argv):
    if len(argv) > 2 and argv[1] == "--search":
        n = int(argv[2])
        print("old f32 fallback differs on %d of %d random lanes" % (search(n), n))
        return 0
    check = len(argv) > 1 and argv[1] == "--check"
    bad = 0
    for name, text in files().items():
        path = os.path.join(HERE, name)
        if check:
            cur = open(path, "r", encoding="utf-8", newline="").read() if os.path.exists(path) else None
            if cur != text:
                print("STALE %s" % name)
                bad += 1
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
    if check:
        print("FMA-FALLBACK-GEN %s" % ("ok" if bad == 0 else "stale"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
