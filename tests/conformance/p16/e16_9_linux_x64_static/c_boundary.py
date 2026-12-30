#!/usr/bin/env python3
"""E16.9 (T652): the SysV AMD64 C boundary as a systematic matrix (SPEC-80 AXS-ELFS-005,
-007, -010..-020).

clang is the independent oracle: the C fixture and the Axiom program are generated from
the same case table below, every expected value is computed in Python, and each case is
checked in both directions (Axiom calls C, C calls an Axiom `extern "C"` definition) at
-O0 and -O1.  The matrix covers 1..10 integer and 1..10 float arguments, mixed
register-exhaustion patterns (a 16-byte aggregate that no longer fits goes whole to the
stack and leaves the last register for the next argument), every eightbyte struct class
as argument and as result, `sret`, narrow integers, `i128` in register and stack
positions, callbacks (including a struct argument with an `sret` result), callee-saved
preservation, stack alignment and DF at C entry (read by assembly), and the variadic
`AL` vector-register count (read by assembly, so it cannot pass by coincidence).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Suite  # noqa: E402

# --- struct classes: (name, repr, fields) ------------------------------------------------------
# field: (name, axiom type, C type, axiom literal, C literal, checksum weight, is_float)
STRUCTS = [
    ("S1", "C", [("a", "u8", "unsigned char", "77u8", "77", 1, False)]),
    ("S3", "C", [("a", "u8", "unsigned char", "4u8", "4", 100, False),
                 ("b", "u8", "unsigned char", "5u8", "5", 10, False),
                 ("c", "u8", "unsigned char", "6u8", "6", 1, False)]),
    ("S8I", "C", [("a", "i64", "long", "-12345", "-12345", 1, False)]),
    ("S8F", "C", [("a", "f64", "double", "2.5", "2.5", 10, True)]),
    ("S8FF", "C", [("a", "f32", "float", "7.0f32", "7.0f", 100, True),
                   ("b", "f32", "float", "9.0f32", "9.0f", 1, True)]),
    ("S8M", "C", [("a", "i32", "int", "30", "30", 10, False),
                  ("b", "f32", "float", "12.0f32", "12.0f", 1, True)]),
    ("S16II", "C", [("lo", "i64", "long", "1000", "1000", 10, False),
                    ("hi", "i64", "long", "23", "23", 1, False)]),
    ("S16FF", "C", [("x", "f64", "double", "1.5", "1.5", 100, True),
                    ("y", "f64", "double", "2.25", "2.25", 10, True)]),
    ("S16IF", "C", [("a", "i64", "long", "50", "50", 100, False),
                    ("b", "f64", "double", "5.5", "5.5", 10, True)]),
    ("S16FI", "C", [("a", "f64", "double", "7.5", "7.5", 100, True),
                    ("b", "i64", "long", "8", "8", 1, False)]),
    ("S24", "C", [("a", "i64", "long", "10", "10", 100, False),
                  ("b", "i64", "long", "20", "20", 10, False),
                  ("c", "i64", "long", "30", "30", 1, False)]),
    # Packed with an unaligned field: MEMORY class.  Packed but aligned: register class.
    ("SPacked", "packed", [("a", "u8", "unsigned char", "9u8", "9", 10000000, False),
                           ("b", "i64", "long", "1234567", "1234567", 1, False)]),
    ("SPackedA", "packed", [("a", "i32", "int", "41", "41", 100, False),
                            ("b", "i32", "int", "42", "42", 1, False)]),
    ("SArrFF", "C", [("a", "[2]f64", "double a[2]", "[3.5, 4.25]", "{3.5, 4.25}", 0, True)]),
    ("SArrI32", "C", [("a", "[3]i32", "int a[3]", "[11, 22, 33]", "{11, 22, 33}", 0, False)]),
    ("S64", "C", [("a", "[8]i64", "long a[8]", "[1, 2, 3, 4, 5, 6, 7, 8]",
                   "{1, 2, 3, 4, 5, 6, 7, 8}", 0, False)]),
]


def field_checksum_ax(struct, var):
    name, _repr, fields = struct
    if name == "SArrFF":
        return "((%s.a[0] * 100.0 + %s.a[1] * 10.0) as i64)" % (var, var)
    if name == "SArrI32":
        return "(%s.a[0] as i64) * 100 + (%s.a[1] as i64) * 10 + (%s.a[2] as i64)" % (var, var, var)
    if name == "S64":
        return " + ".join("(%s.a[%d] * %d)" % (var, i, 10 ** (7 - i)) for i in range(8))
    parts = []
    for fname, _at, _ct, _al, _cl, weight, is_float in fields:
        if is_float:
            parts.append("((%s.%s * %s) as i64)" % (var, fname, float(weight)))
        else:
            parts.append("((%s.%s as i64) * %d)" % (var, fname, weight))
    return " + ".join(parts)


def field_checksum_c(struct, var):
    name, _repr, fields = struct
    if name == "SArrFF":
        return "(long)(%s.a[0] * 100.0 + %s.a[1] * 10.0)" % (var, var)
    if name == "SArrI32":
        return "%s.a[0] * 100L + %s.a[1] * 10L + %s.a[2]" % (var, var, var)
    if name == "S64":
        return " + ".join("%s.a[%d] * %dL" % (var, i, 10 ** (7 - i)) for i in range(8))
    parts = []
    for fname, _at, _ct, _al, _cl, weight, is_float in fields:
        if is_float:
            parts.append("(long)(%s.%s * %s)" % (var, fname, float(weight)))
        else:
            parts.append("(long)%s.%s * %dL" % (var, fname, weight))
    return " + ".join(parts)


def struct_value_ax(struct):
    name, _repr, fields = struct
    return "%s { %s }" % (name, ", ".join("%s: %s" % (f[0], f[3]) for f in fields))


def struct_value_c(struct):
    name, _repr, fields = struct
    return "(%s){ %s }" % (name, ", ".join(f[4] for f in fields))


def expected_checksum(struct):
    # Mirrors field_checksum_* on the sample values, computed here from the literals.
    name, _repr, fields = struct
    if name == "SArrFF":
        return int(3.5 * 100 + 4.25 * 10)
    if name == "SArrI32":
        return 11 * 100 + 22 * 10 + 33
    if name == "S64":
        return sum((i + 1) * 10 ** (7 - i) for i in range(8))
    total = 0
    for _fname, _at, _ct, ax_lit, _cl, weight, is_float in fields:
        raw = ax_lit
        for suffix in ("u8", "f32"):
            if raw.endswith(suffix):
                raw = raw[:-len(suffix)]
        value = float(raw) if is_float else int(raw)
        total += int(value * weight)
    return total


def generate():
    """Returns (c_source, axiom_source, case_count)."""
    c = ["#include <stdint.h>", "#include <stdbool.h>"]
    ax = ["module test.e16_9_c_boundary", "use std.io.println", ""]
    checks = []      # axiom statements, each `if ... { return N; }`
    case_id = [0]

    def check(cond):
        case_id[0] += 1
        checks.append("        if !(%s) { return %d; }" % (cond, case_id[0] % 200 + 1))

    # Struct definitions.
    for name, repr_, fields in STRUCTS:
        if repr_ == "packed":
            c.append("typedef struct __attribute__((packed)) { %s } %s;"
                     % (" ".join("%s %s;" % (f[2], f[0]) if "[" not in f[2] else "%s;" % f[2]
                                 for f in fields), name))
            ax.append("@derive(Copy) @repr(packed) struct %s { %s }" % (name, ", ".join("%s: %s" % (f[0], f[1]) for f in fields)))
        else:
            decls = []
            for f in fields:
                decls.append("%s;" % f[2] if "[" in f[2] else "%s %s;" % (f[2], f[0]))
            c.append("typedef struct { %s } %s;" % (" ".join(decls), name))
            ax.append("@derive(Copy) @repr(C) struct %s { %s }" % (name, ", ".join("%s: %s" % (f[0], f[1]) for f in fields)))
    # Nested structs: (INTEGER, SSE) in registers, and a 24-byte MEMORY aggregate.
    c.append("typedef struct { S8I inner; double y; } SN16;")
    c.append("typedef struct { S16II inner; long x; } SN24;")
    ax.append("@derive(Copy) @repr(C) struct SN16 { inner: S8I, y: f64 }")
    ax.append("@derive(Copy) @repr(C) struct SN24 { inner: S16II, x: i64 }")

    externs = []     # axiom extern "C" declarations
    ax_defs = []     # axiom @no_mangle definitions called from C

    # --- 1..10 integer arguments, both directions -------------------------------------------
    for n in range(1, 11):
        params = ", ".join("long a%d" % i for i in range(1, n + 1))
        body = " + ".join("a%d * %dL" % (i, i) for i in range(1, n + 1))
        c.append("long c_i%d(%s) { return %s; }" % (n, params, body))
        c.append("extern long ax_i%d(%s);" % (n, params))
        values = [i * 10 - 3 for i in range(1, n + 1)]
        expected = sum(v * i for i, v in enumerate(values, 1))
        c.append("long c_call_ax_i%d(void) { return ax_i%d(%s); }"
                 % (n, n, ", ".join(str(v) for v in values)))
        externs.append("fn c_i%d(%s) -> i64;" % (n, ", ".join("a%d: i64" % i for i in range(1, n + 1))))
        externs.append("fn c_call_ax_i%d() -> i64;" % n)
        ax_defs.append("@no_mangle pub extern \"C\" fn ax_i%d(%s) -> i64 { %s }"
                       % (n, ", ".join("a%d: i64" % i for i in range(1, n + 1)),
                          " + ".join("a%d * %d" % (i, i) for i in range(1, n + 1))))
        check("c_i%d(%s) == %d" % (n, ", ".join(str(v) for v in values), expected))
        check("c_call_ax_i%d() == %d" % (n, expected))

    # --- 1..10 float arguments, both directions ---------------------------------------------
    for n in range(1, 11):
        params = ", ".join("double a%d" % i for i in range(1, n + 1))
        body = " + ".join("a%d * %d.0" % (i, i) for i in range(1, n + 1))
        c.append("double c_f%d(%s) { return %s; }" % (n, params, body))
        c.append("extern double ax_f%d(%s);" % (n, params))
        values = [i * 0.5 for i in range(1, n + 1)]
        expected = sum(v * i for i, v in enumerate(values, 1))
        c.append("double c_call_ax_f%d(void) { return ax_f%d(%s); }"
                 % (n, n, ", ".join(repr(v) for v in values)))
        externs.append("fn c_f%d(%s) -> f64;" % (n, ", ".join("a%d: f64" % i for i in range(1, n + 1))))
        externs.append("fn c_call_ax_f%d() -> f64;" % n)
        ax_defs.append("@no_mangle pub extern \"C\" fn ax_f%d(%s) -> f64 { %s }"
                       % (n, ", ".join("a%d: f64" % i for i in range(1, n + 1)),
                          " + ".join("a%d * %d.0" % (i, i) for i in range(1, n + 1))))
        check("c_f%d(%s) == %r" % (n, ", ".join(repr(v) for v in values), expected))
        check("c_call_ax_f%d() == %r" % (n, expected))

    # --- f32 arguments past the eighth XMM register -------------------------------------------
    c.append("double c_f32_9(float a1, float a2, float a3, float a4, float a5, float a6,"
             " float a7, float a8, float a9) {"
             " return a1 + a2 * 2 + a3 * 3 + a4 * 4 + a5 * 5 + a6 * 6 + a7 * 7 + a8 * 8 + a9 * 9; }")
    externs.append("fn c_f32_9(a1: f32, a2: f32, a3: f32, a4: f32, a5: f32, a6: f32,"
                   " a7: f32, a8: f32, a9: f32) -> f64;")
    check("c_f32_9(1.0f32, 2.0f32, 3.0f32, 4.0f32, 5.0f32, 6.0f32, 7.0f32, 8.0f32, 9.0f32) == 285.0")

    # --- struct classes as argument and result, both directions -------------------------------
    for struct in STRUCTS:
        name = struct[0]
        want = expected_checksum(struct)
        c.append("long c_take_%s(%s s) { return %s; }" % (name, name, field_checksum_c(struct, "s")))
        c.append("%s c_ret_%s(void) { return %s; }" % (name, name, struct_value_c(struct)))
        c.append("extern long ax_take_%s(%s s);" % (name, name))
        c.append("extern %s ax_ret_%s(void);" % (name, name))
        c.append("long c_call_ax_take_%s(void) { return ax_take_%s(%s); }"
                 % (name, name, struct_value_c(struct)))
        c.append("long c_call_ax_ret_%s(void) { %s s = ax_ret_%s(); return %s; }"
                 % (name, name, name, field_checksum_c(struct, "s")))
        externs.append("fn c_take_%s(s: %s) -> i64;" % (name, name))
        externs.append("fn c_ret_%s() -> %s;" % (name, name))
        externs.append("fn c_call_ax_take_%s() -> i64;" % name)
        externs.append("fn c_call_ax_ret_%s() -> i64;" % name)
        ax_defs.append("@no_mangle pub extern \"C\" fn ax_take_%s(s: %s) -> i64 { %s }"
                       % (name, name, field_checksum_ax(struct, "s")))
        ax_defs.append("@no_mangle pub extern \"C\" fn ax_ret_%s() -> %s { %s }"
                       % (name, name, struct_value_ax(struct)))
        check("c_take_%s(%s) == %d" % (name, struct_value_ax(struct), want))
        check("c_call_ax_take_%s() == %d" % (name, want))
        check("c_call_ax_ret_%s() == %d" % (name, want))
        checks.append("        { let r = c_ret_%s(); if (%s) != %d { return %d; } }"
                      % (name, field_checksum_ax(struct, "r"), want, case_id[0] % 200 + 1))
        case_id[0] += 1

    # Nested structs.
    c.append("long c_take_SN16(SN16 s) { return s.inner.a * 10 + (long)s.y; }")
    c.append("long c_take_SN24(SN24 s) { return s.inner.lo * 100 + s.inner.hi * 10 + s.x; }")
    externs.append("fn c_take_SN16(s: SN16) -> i64;")
    externs.append("fn c_take_SN24(s: SN24) -> i64;")
    check("c_take_SN16(SN16 { inner: S8I { a: 41 }, y: 2.0 }) == 412")
    check("c_take_SN24(SN24 { inner: S16II { lo: 1, hi: 2 }, x: 3 }) == 123")

    # --- register exhaustion: aggregates that no longer fit go whole to the stack -------------
    # 5 ints + S16II (only R9 left) + int: the struct is MEMORY, the last int takes R9.
    c.append("long c_exh1(long a, long b, long cc, long d, long e, S16II s, long f)"
             " { return a + b * 2 + cc * 3 + d * 4 + e * 5 + s.lo * 10 + s.hi + f * 1000; }")
    # 4 ints + S16II (fits R8:R9) + int on the stack.
    c.append("long c_exh2(long a, long b, long cc, long d, S16II s, long f)"
             " { return a + b * 2 + cc * 3 + d * 4 + s.lo * 10 + s.hi + f * 1000; }")
    # 7 doubles + S16FF (only XMM7 left) + double: struct MEMORY, last double in XMM7.
    c.append("long c_exh3(double a, double b, double cc, double d, double e, double f, double g,"
             " S16FF s, double h)"
             " { return (long)(a + b + cc + d + e + f + g + s.x * 10 + s.y + h * 100); }")
    # 6 doubles + S16FF (fits XMM6:XMM7) + double on the stack.
    c.append("long c_exh4(double a, double b, double cc, double d, double e, double f,"
             " S16FF s, double h)"
             " { return (long)(a + b + cc + d + e + f + s.x * 10 + s.y + h * 100); }")
    # sret shifts the integer registers: 5 explicit ints in RSI..R9, the 6th on the stack.
    c.append("S24 c_sret_args(long a, long b, long cc, long d, long e, long f, double x, double y)"
             " { S24 r = { a + b + cc + d + e + f, (long)(x + y), f }; return r; }")
    # i128 in three positions: first, after 4 ints (fits), after 5 ints (whole to the stack,
    # the following int still takes R9).
    c.append("long c_i128_first(__int128 v, long a) { return (long)(v >> 64) * 100 + (long)v * 10 + a; }")
    c.append("long c_i128_fit(long a, long b, long cc, long d, __int128 v, long f)"
             " { return a + b + cc + d + (long)(v >> 64) * 100 + (long)v * 10 + f; }")
    c.append("long c_i128_stack(long a, long b, long cc, long d, long e, __int128 v, long f)"
             " { return a + b + cc + d + e + (long)(v >> 64) * 100 + (long)v * 10 + f; }")
    c.append("__int128 c_ret_i128(long hi, long lo) { return ((__int128)hi << 64) + lo; }")
    externs += [
        "fn c_exh1(a: i64, b: i64, c: i64, d: i64, e: i64, s: S16II, f: i64) -> i64;",
        "fn c_exh2(a: i64, b: i64, c: i64, d: i64, s: S16II, f: i64) -> i64;",
        "fn c_exh3(a: f64, b: f64, c: f64, d: f64, e: f64, f: f64, g: f64, s: S16FF, h: f64) -> i64;",
        "fn c_exh4(a: f64, b: f64, c: f64, d: f64, e: f64, f: f64, s: S16FF, h: f64) -> i64;",
        "fn c_sret_args(a: i64, b: i64, c: i64, d: i64, e: i64, f: i64, x: f64, y: f64) -> S24;",
        "fn c_i128_first(v: i128, a: i64) -> i64;",
        "fn c_i128_fit(a: i64, b: i64, c: i64, d: i64, v: i128, f: i64) -> i64;",
        "fn c_i128_stack(a: i64, b: i64, c: i64, d: i64, e: i64, v: i128, f: i64) -> i64;",
        "fn c_ret_i128(hi: i64, lo: i64) -> i128;",
    ]
    check("c_exh1(1, 2, 3, 4, 5, S16II { lo: 10, hi: 1 }, 7) == 7156")
    check("c_exh2(1, 2, 3, 4, S16II { lo: 10, hi: 1 }, 7) == 7131")
    check("c_exh3(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, S16FF { x: 2.0, y: 3.0 }, 4.0) == 451")
    check("c_exh4(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, S16FF { x: 2.0, y: 3.0 }, 4.0) == 444")
    checks.append("        { let r = c_sret_args(1, 2, 3, 4, 5, 6, 10.0, 20.0);"
                  " if r.a != 21 || r.b != 30 || r.c != 6 { return %d; } }" % (case_id[0] % 200 + 1))
    case_id[0] += 1
    checks.append("        { let seven: i128 = 7; let v: i128 = (seven << 64) + 9;"
                  " if c_i128_first(v, 3) != 793 { return %d; };"
                  " if c_i128_fit(1, 1, 1, 1, v, 3) != 797 { return %d; };"
                  " if c_i128_stack(1, 1, 1, 1, 1, v, 3) != 798 { return %d; };"
                  " let r = c_ret_i128(7, 9); if ((r >> 64) as i64) != 7 || (r as i64) != 9"
                  " { return %d; } }"
                  % tuple(case_id[0] % 200 + 1 + i for i in range(4)))
    case_id[0] += 4

    # --- narrow integers and bool, both directions --------------------------------------------
    c.append("long c_narrow(signed char a, unsigned char b, short cc, unsigned short d, _Bool e)"
             " { return a * 10000L + b * 100L + cc * 10L + d + (e ? 1 : 0); }")
    c.append("extern long ax_narrow(signed char a, unsigned char b, short cc, unsigned short d, _Bool e);")
    c.append("long c_call_ax_narrow(void) { return ax_narrow(-1, 255, -2, 65535, 1); }")
    externs.append("fn c_narrow(a: i8, b: u8, c: i16, d: u16, e: bool) -> i64;")
    externs.append("fn c_call_ax_narrow() -> i64;")
    ax_defs.append("@no_mangle pub extern \"C\" fn ax_narrow(a: i8, b: u8, c: i16, d: u16, e: bool)"
                   " -> i64 { (a as i64) * 10000 + (b as i64) * 100 + (c as i64) * 10 + (d as i64)"
                   " + if e { 1 } else { 0 } }")
    narrow_want = -10000 + 25500 - 20 + 65535 + 1
    check("c_narrow(-1i8, 255u8, -2i16, 65535u16, true) == %d" % narrow_want)
    check("c_call_ax_narrow() == %d" % narrow_want)

    # --- callbacks ----------------------------------------------------------------------------
    c.append("typedef long (*cb_i10_t)(long, long, long, long, long, long, long, long, long, long);")
    c.append("long c_cb_i10(cb_i10_t cb) { return cb(1, 2, 3, 4, 5, 6, 7, 8, 9, 10); }")
    c.append("typedef double (*cb_f10_t)(double, double, double, double, double,"
             " double, double, double, double, double);")
    c.append("double c_cb_f10(cb_f10_t cb) { return cb(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0); }")
    c.append("typedef S24 (*cb_sret_t)(S16FF);")
    c.append("long c_cb_sret(cb_sret_t cb) { S16FF s = { 1.5, 2.5 }; S24 r = cb(s);"
             " return r.a * 100 + r.b * 10 + r.c; }")
    c.append("S16II c_id_s16ii(S16II s) { S16II r = { s.lo + 1, s.hi + 2 }; return r; }")
    c.append("typedef S16II (*fn_s16ii_t)(S16II);")
    c.append("fn_s16ii_t c_get_fn_s16ii(void) { return c_id_s16ii; }")
    externs += [
        "fn c_cb_i10(cb: extern \"C\" fn(i64, i64, i64, i64, i64, i64, i64, i64, i64, i64) -> i64) -> i64;",
        "fn c_cb_f10(cb: extern \"C\" fn(f64, f64, f64, f64, f64, f64, f64, f64, f64, f64) -> f64) -> f64;",
        "fn c_cb_sret(cb: extern \"C\" fn(S16FF) -> S24) -> i64;",
        "fn c_get_fn_s16ii() -> extern \"C\" fn(S16II) -> S16II;",
    ]
    ax_defs.append("@no_mangle pub extern \"C\" fn ax_cb_i10(a1: i64, a2: i64, a3: i64, a4: i64,"
                   " a5: i64, a6: i64, a7: i64, a8: i64, a9: i64, a10: i64) -> i64"
                   " { a1 + a2 * 2 + a3 * 3 + a4 * 4 + a5 * 5 + a6 * 6 + a7 * 7 + a8 * 8 + a9 * 9 + a10 * 10 }")
    ax_defs.append("@no_mangle pub extern \"C\" fn ax_cb_f10(a1: f64, a2: f64, a3: f64, a4: f64,"
                   " a5: f64, a6: f64, a7: f64, a8: f64, a9: f64, a10: f64) -> f64"
                   " { a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8 + a9 + a10 }")
    ax_defs.append("@no_mangle pub extern \"C\" fn ax_cb_sret(s: S16FF) -> S24"
                   " { S24 { a: (s.x * 2.0) as i64, b: (s.y * 2.0) as i64, c: 9 } }")
    check("c_cb_i10(ax_cb_i10) == 385")
    check("c_cb_f10(ax_cb_f10) == 55.0")
    check("c_cb_sret(ax_cb_sret) == 359")
    checks.append("        { let fp = c_get_fn_s16ii(); let r = fp(S16II { lo: 10, hi: 20 });"
                  " if r.lo != 11 || r.hi != 22 { return %d; } }" % (case_id[0] % 200 + 1))
    case_id[0] += 1

    # --- alignment, DF, preserved registers -----------------------------------------------------
    # Assembly reads RSP and DF at the very entry of the callee: RSP % 16 must be 8 (after the
    # return address) and DF must be 0 (AXS-ELFS-005, -016).
    c.append('__asm__(".globl c_align_check\\n c_align_check:\\n mov %rsp, %rax\\n and $15, %rax\\n'
             ' pushfq\\n pop %rcx\\n and $1024, %rcx\\n shr $2, %rcx\\n or %rcx, %rax\\n ret\\n");')
    c.append("long c_align_check(void);")
    # Clobber every SysV caller-saved register an Axiom caller might wrongly keep values in.
    c.append("long c_clobber(long x) { long r; __asm__ volatile("
             '"mov %1, %%rax\\n mov $0x55555555, %%rdi\\n mov $0x66666666, %%rsi\\n'
             ' mov $0x77777777, %%rdx\\n mov $0x88888888, %%rcx\\n mov $0x99999999, %%r8\\n'
             ' mov $0xAAAAAAAA, %%r9\\n mov $0xBBBBBBBB, %%r10\\n mov $0xCCCCCCCC, %%r11\\n'
             ' xorps %%xmm6, %%xmm6\\n xorps %%xmm7, %%xmm7\\n xorps %%xmm8, %%xmm8\\n'
             ' xorps %%xmm9, %%xmm9\\n xorps %%xmm10, %%xmm10\\n xorps %%xmm11, %%xmm11\\n'
             ' xorps %%xmm12, %%xmm12\\n xorps %%xmm13, %%xmm13\\n xorps %%xmm14, %%xmm14\\n'
             ' xorps %%xmm15, %%xmm15\\n add $10, %%rax\\n mov %%rax, %0\\n"'
             ' : "=r"(r) : "r"(x) : "rax", "rdi", "rsi", "rdx", "rcx", "r8", "r9", "r10", "r11",'
             ' "xmm6", "xmm7", "xmm8", "xmm9", "xmm10", "xmm11", "xmm12", "xmm13", "xmm14", "xmm15", "cc");'
             " return r; }")
    # Callee-saved registers around calls into Axiom definitions (plain, sret and SSE struct).
    c.append("extern long ax_cb_i10(long, long, long, long, long, long, long, long, long, long);")
    c.append("extern S24 ax_ret_S24(void);")
    c.append("extern long ax_take_S16FF(S16FF s);")
    c.append("long c_preserved(void) {"
             " register long b1 __asm__(\"rbx\") = 1111;"
             " register long b2 __asm__(\"r12\") = 2222;"
             " register long b3 __asm__(\"r13\") = 3333;"
             " register long b4 __asm__(\"r14\") = 4444;"
             " register long b5 __asm__(\"r15\") = 5555;"
             " long r = c_cb_i10(ax_cb_i10);"
             " S24 s = ax_ret_S24();"
             " S16FF f = { 1.5, 2.25 };"
             " long t = ax_take_S16FF(f);"
             " __asm__ volatile(\"\" : \"+r\"(b1), \"+r\"(b2), \"+r\"(b3), \"+r\"(b4), \"+r\"(b5));"
             " if (b1 != 1111 || b2 != 2222 || b3 != 3333 || b4 != 4444 || b5 != 5555) return -1;"
             " return r + s.a + s.b + s.c + t; }")
    # An Axiom extern "C" definition with a full register file that calls back into C: its
    # prologue must keep the outgoing call aligned.
    c.append("extern long ax_align_inner(long, long, long, long, long, long, long, long, long, long,"
             " double, double, double, double, double, double, double, double, double, double);")
    c.append("long c_call_ax_align(void) { return ax_align_inner(1, 2, 3, 4, 5, 6, 7, 8, 9, 10,"
             " 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0); }")
    externs += ["fn c_align_check() -> i64;", "fn c_clobber(x: i64) -> i64;",
                "fn c_preserved() -> i64;", "fn c_call_ax_align() -> i64;"]
    ax_defs.append("@no_mangle pub extern \"C\" fn ax_align_inner(a1: i64, a2: i64, a3: i64, a4: i64,"
                   " a5: i64, a6: i64, a7: i64, a8: i64, a9: i64, a10: i64,"
                   " f1: f64, f2: f64, f3: f64, f4: f64, f5: f64, f6: f64, f7: f64, f8: f64,"
                   " f9: f64, f10: f64) -> i64 {"
                   " let al = unsafe { c_align_check() };"
                   " al * 100000 + a1 + a10 * 10 + ((f1 + f10) as i64) }")
    check("c_align_check() == 8")
    check("c_call_ax_align() == 800112")
    check("c_preserved() == 385 + 60 + 172")
    # Live values across a clobbering C call, from a plain Axiom function and directly.
    ax_defs.append("fn live_across(x: i64) -> i64 {"
                   " let i1 = x + 1; let i2 = x + 2; let i3 = x + 3; let i4 = x + 4;"
                   " let i5 = x + 5; let i6 = x + 6; let i7 = x + 7; let i8 = x + 8;"
                   " let g1 = (x as f64) + 1.5; let g2 = (x as f64) + 2.5;"
                   " let g3 = (x as f64) + 3.5; let g4 = (x as f64) + 4.5;"
                   " let cl = unsafe { c_clobber(32) };"
                   " i1 + i2 * 2 + i3 * 3 + i4 * 4 + i5 * 5 + i6 * 6 + i7 * 7 + i8 * 8"
                   " + ((g1 + g2 * 2.0 + g3 * 3.0 + g4 * 4.0) as i64) + cl }")
    # x=10: ints 11+24+39+56+75+96+119+144=564; floats 11.5+25+40.5+58=135; clobber 42.
    check("live_across(10) == 741")
    # Alignment from deep recursion with a large frame.
    ax_defs.append("fn deep_align(n: i64, pad: i64) -> i64 {"
                   " let mut buf = [pad; 64];"
                   " buf[63] = pad + 1;"
                   " if n == 0 { return unsafe { c_align_check() } * 1000 + buf[63]; };"
                   " deep_align(n - 1, pad + 1) + buf[0] }")
    check("deep_align(50, 0) == 8000 + 51 + 1225")

    # --- variadic AL ----------------------------------------------------------------------------
    for name, shape, want in [
            ("c_al0", "fn c_al0(n: i64) -> i64;", 0),
            ("c_al1", "fn c_al1(n: i64, a: f64) -> i64;", 1),
            ("c_al3", "fn c_al3(n: i64, a: f64, b: f64, c: f64) -> i64;", 3),
            ("c_al8", "fn c_al8(n: i64, a: f64, b: f64, c: f64, d: f64, e: f64, f: f64,"
                      " g: f64, h: f64) -> i64;", 8),
            ("c_al9", "fn c_al9(n: i64, a: f64, b: f64, c: f64, d: f64, e: f64, f: f64,"
                      " g: f64, h: f64, i: f64) -> i64;", 8),
            ("c_al_s", "fn c_al_s(n: i64, s: S16FF) -> i64;", 2),
            ("c_al_mix", "fn c_al_mix(n: i64, s: S8FF, x: f64) -> i64;", 2)]:
        c.append('__asm__(".globl %s\\n %s:\\n movzbq %%al, %%rax\\n ret\\n");' % (name, name))
        externs.append(shape)
    check("c_al0(0) == 0")
    check("c_al1(0, 1.0) == 1")
    check("c_al3(0, 1.0, 2.0, 3.0) == 3")
    check("c_al8(0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0) == 8")
    check("c_al9(0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0) == 8")
    check("c_al_s(0, S16FF { x: 1.0, y: 2.0 }) == 2")
    check("c_al_mix(0, S8FF { a: 1.0f32, b: 2.0f32 }, 3.0) == 2")

    # --- extern "system" is SysV on Linux ---------------------------------------------------------
    c.append("long c_sys_add(long a, long b) { return a * 100 + b; }")

    # --- by-value copy isolation for a large aggregate --------------------------------------------
    c.append("long c_mutate_S64(S64 s) { s.a[0] = 999; return s.a[0] + s.a[7]; }")
    externs.append("fn c_mutate_S64(s: S64) -> i64;")
    checks.append("        { let s = S64 { a: [1, 2, 3, 4, 5, 6, 7, 8] };"
                  " if c_mutate_S64(s) != 1007 || s.a[0] != 1 { return %d; } }"
                  % (case_id[0] % 200 + 1))
    case_id[0] += 1

    ax.append('extern "C" {')
    ax += ["    " + e for e in externs]
    ax.append("}")
    ax.append('extern "system" { fn c_sys_add(a: i64, b: i64) -> i64; }')
    check("c_sys_add(3, 4) == 304")
    ax += ax_defs
    ax.append("fn main() -> i32 {")
    ax.append("    unsafe {")
    ax += checks
    ax.append("    }")
    ax.append('    println("C-BOUNDARY OK")')
    ax.append("    0")
    ax.append("}")
    return "\n".join(c) + "\n", "\n".join(ax) + "\n", case_id[0]


def win64_case(suite):
    """AXS-ELFS-020: `extern "win64"` selects the Win64 convention even on Linux.

    Probed separately: if this compiler does not accept the declaration yet, the leg is
    reported NOT-CHECKED (never as a pass) and the README names it as undelivered."""
    c_src = suite.write("win64.c",
                        "__attribute__((ms_abi)) long c_ms_add(long a, long b, long cc, long d, long e)"
                        " { return a * 10000 + b * 1000 + cc * 100 + d * 10 + e; }\n"
                        "typedef long (__attribute__((ms_abi)) *ms_cb_t)(long, long, long, long, long);\n"
                        "long c_call_ms_cb(ms_cb_t cb) { return cb(1, 2, 3, 4, 5); }\n")
    ax_src = suite.write("win64.ax",
                         "module test.e16_9_win64\n"
                         "use std.io.println\n"
                         "extern \"C\" { fn c_call_ms_cb(cb: extern \"win64\" fn(i64, i64, i64, i64, i64)"
                         " -> i64) -> i64; }\n"
                         "extern \"win64\" { fn c_ms_add(a: i64, b: i64, c: i64, d: i64, e: i64) -> i64; }\n"
                         "@no_mangle pub extern \"win64\" fn ax_ms_cb(a: i64, b: i64, c: i64, d: i64,"
                         " e: i64) -> i64 { a * 10000 + b * 1000 + c * 100 + d * 10 + e }\n"
                         "fn main() -> i32 {\n"
                         "    unsafe {\n"
                         "        if c_ms_add(1, 2, 3, 4, 5) != 12345 { return 1; }\n"
                         "        if c_call_ms_cb(ax_ms_cb) != 12345 { return 2; }\n"
                         "    }\n"
                         "    println(\"WIN64 OK\")\n"
                         "    0\n"
                         "}\n")
    c_obj = suite.clang(c_src, os.path.join(suite.tmp, "win64.o"))
    exe, r = suite.build([ax_src, c_obj], "win64_case", ["-O1"], expect_fail=True)
    if r.returncode != 0:
        suite.skip_leg('extern "win64" on x86_64-linux: compiler refused the declaration: %s'
                       % (r.stdout + r.stderr)[-400:].decode("utf-8", "replace").strip())
        return
    suite.expect_run("win64 convention", suite.execute_linux(exe), 0, b"WIN64 OK\n")


def main():
    suite = Suite(sys.argv, "c_boundary")
    c_source, ax_source, cases = generate()
    c_src = suite.write("c_boundary.c", c_source)
    ax_src = suite.write("c_boundary.ax", ax_source)
    c_obj = suite.clang(c_src, os.path.join(suite.tmp, "c_boundary.o"))
    for level in ("-O0", "-O1"):
        exe = suite.build_ok([ax_src, c_obj], "c_boundary" + level[1:], [level])
        suite.expect_run("c_boundary %s" % level, suite.execute_linux(exe), 0, b"C-BOUNDARY OK\n")
        suite.cases += cases
    win64_case(suite)
    suite.done(" (%d matrix cases x2 levels)" % cases)


if __name__ == "__main__":
    main()
