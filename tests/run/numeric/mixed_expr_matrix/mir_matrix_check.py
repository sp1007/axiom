#!/usr/bin/env python3
"""T462 / REQ-OWNER-007 golden `--emit=mir` checker for Patterns A, B, C, D.

SPEC-41 AXS-FLT-034 (INV-FLT-002): every implicit numeric promotion is materialized
as an explicit `MIR_RVALUE_CAST` temporary (`IntToInt`, `IntToFloat`, `FloatConvert`)
before each binary arithmetic, bitwise, comparison, or array-index instruction, so
every MIR binary instruction (except shifts `<<`, `>>`) has 100% homogeneous operand types.

Usage:
    mir_matrix_check.py <compiler> <mir_patterns.ax>
    mir_matrix_check.py --selftest
"""

import re
import subprocess
import sys

LOCAL_RE = re.compile(r"^\s*let (?:mut )?_(\d+): (type#\d+|\[[^\]]+\]type#\d+);")
CAST_RE = re.compile(
    r"^\s*_(\d+) = (?:copy|move) _(\d+) as (type#\d+)(?: \((IntToFloat|FloatConvert|FloatToInt|IntToInt)\))?;"
)
BIN_RE = re.compile(
    r"(?:copy|move) _(\d+) (\+|-|\*|/|%|&|\||\^|<<|>>|<=|>=|<|>|==|!=) (?:copy|move) _(\d+)"
)
INDEX_RE = re.compile(r"\(\*\(_\d+\)\)\[_(\d+)\]|\(_\d+\)\[_(\d+)\]|\b_\d+\[_(\d+)\]")
CONST_BIN_RE = re.compile(
    r"(?:const (f32|f64)#[0-9a-fA-F]+|const -?\d+|(?:copy|move) _(\d+)) "
    r"(\+|-|\*|/|%|&|\||\^|<<|>>|<=|>=|<|>|==|!=) "
    r"(?:const (f32|f64)#[0-9a-fA-F]+|const -?\d+|(?:copy|move) _(\d+))"
)


def split_bodies(text):
    bodies, cur = [], None
    for line in text.splitlines():
        if line.startswith("mir_body {"):
            cur = []
            bodies.append(cur)
        elif cur is not None:
            cur.append(line)
    return bodies


def analyse(body):
    types, casts, binops, indexes = {}, [], [], []
    for line in body:
        m = LOCAL_RE.match(line)
        if m:
            types[int(m.group(1))] = m.group(2)
            continue
        m = CAST_RE.match(line)
        if m:
            casts.append((int(m.group(1)), int(m.group(2)), m.group(3), m.group(4) or "IntToInt"))
        for m in BIN_RE.finditer(line):
            binops.append((int(m.group(1)), m.group(2), int(m.group(3)), line.strip()))
        m = INDEX_RE.search(line)
        if m:
            indexes.append(int(m.group(1) or m.group(2) or m.group(3)))
    return types, casts, binops, indexes


def check_homogeneous(types, casts, binops, allow_usize_id_cast=False):
    for (d, s, t, kind) in casts:
        if types.get(s) == t:
            if allow_usize_id_cast and kind == "IntToInt" and t == "type#15":
                continue
            return f"identity cast _{s} -> {t} ({kind})"
    for (a, op, b, line) in binops:
        if op in ("<<", ">>"):
            continue
        if a in types and b in types and types[a] != types[b]:
            return f"mixed-type operands {types[a]} vs {types[b]} in `{line}`"
    return None


def fail(msg):
    sys.stderr.write("MIR-MATRIX-CHECK FAIL: %s\n" % msg)
    return 1


def selftest():
    bad_mixed = [
        "mir_body {",
        "    let mut _0: type#1073680228;",
        "    let _1: type#1073680228;",
        "    let _2: type#8;",
        "    bb0: {",
        "        _0 = copy _1 + copy _2;",
        "    }",
        "}",
    ]
    types, casts, binops, _ = analyse(split_bodies("\n".join(bad_mixed))[0])
    if check_homogeneous(types, casts, binops) is None:
        return fail("selftest: mixed f64 + i32 was not detected")

    bad_f32_f64 = [
        "mir_body {",
        "    let mut _0: type#1073680228;",
        "    let _1: type#1073680178;",
        "    let _2: type#1073680228;",
        "    bb0: {",
        "        _0 = copy _1 * copy _2;",
        "    }",
        "}",
    ]
    types, casts, binops, _ = analyse(split_bodies("\n".join(bad_f32_f64))[0])
    if check_homogeneous(types, casts, binops) is None:
        return fail("selftest: mixed f32 * f64 was not detected")

    bad_id_cast = [
        "mir_body {",
        "    let mut _0: type#1073680228;",
        "    let _1: type#1073680228;",
        "    bb0: {",
        "        _0 = copy _1 as type#1073680228 (FloatConvert);",
        "    }",
        "}",
    ]
    types, casts, binops, _ = analyse(split_bodies("\n".join(bad_id_cast))[0])
    if check_homogeneous(types, casts, binops) is None:
        return fail("selftest: identity cast was not detected")

    sys.stdout.buffer.write(b"MIR-MATRIX SELFTEST OK\n")
    return 0


def main(argv):
    if argv[:1] == ["--selftest"]:
        return selftest()
    if len(argv) < 2:
        return fail("usage: mir_matrix_check.py <compiler> <program.ax>")
    compiler, program = argv[0], argv[1]
    proc = subprocess.run([compiler, "inspect", "--emit=mir", program], capture_output=True, timeout=300)
    if proc.returncode != 0:
        return fail("inspect exit %d: %s" % (proc.returncode, proc.stderr.decode("utf-8", "replace")[:1500]))
    bodies = split_bodies(proc.stdout.decode("utf-8", "replace"))
    if len(bodies) < 4:
        return fail("expected at least 4 mir_body blocks (Patterns A-D), got %d" % len(bodies))

    # Body 0: Pattern A(a: f64, w: f32, i: i32, k: i16, u: u16, n: usize, base: i64) -> f64
    types, casts, binops, _ = analyse(bodies[0])
    v = check_homogeneous(types, casts, binops)
    if v:
        return fail("pattern_a: " + v)
    t_f64, t_f32, t_i32, t_i16, t_u16, t_usize, t_i64 = (
        types[1], types[2], types[3], types[4], types[5], types[6], types[7]
    )
    if not any(types.get(s) == t_i16 and t == t_i32 and k == "IntToInt" for (d, s, t, k) in casts):
        return fail("pattern_a: missing i16 -> i32 IntToInt cast")
    if not any(types.get(s) == t_u16 and t == t_usize and k == "IntToInt" for (d, s, t, k) in casts):
        return fail("pattern_a: missing u16 -> usize IntToInt cast")
    if not any(types.get(s) == t_u16 and t == t_i64 and k == "IntToInt" for (d, s, t, k) in casts):
        return fail("pattern_a: missing u16 -> i64 IntToInt cast")
    if not any(types.get(s) == t_i32 and t == t_f64 and k == "IntToFloat" for (d, s, t, k) in casts):
        return fail("pattern_a: missing i32 -> f64 IntToFloat cast")
    if not any(types.get(s) == t_usize and t == t_f64 and k == "IntToFloat" for (d, s, t, k) in casts):
        return fail("pattern_a: missing usize -> f64 IntToFloat cast")
    if not any(types.get(s) == t_i64 and t == t_f64 and k == "IntToFloat" for (d, s, t, k) in casts):
        return fail("pattern_a: missing i64 -> f64 IntToFloat cast")
    if not any(types.get(s) == t_f32 and t == t_f64 and k == "FloatConvert" for (d, s, t, k) in casts):
        return fail("pattern_a: missing f32 -> f64 FloatConvert cast")

    # Body 1: Pattern B(mask: u32, sh: u8, delta: i8, step: isize, scale: f64) -> f64
    types, casts, binops, _ = analyse(bodies[1])
    v = check_homogeneous(types, casts, binops)
    if v:
        return fail("pattern_b: " + v)
    t_u32, t_u8, t_i8, t_isize, t_f64 = types[1], types[2], types[3], types[4], types[5]
    shifts = [b for b in binops if b[1] in ("<<", ">>")]
    if not any(types.get(a) == t_u32 and types.get(b) == t_u8 for (a, op, b, _) in shifts):
        return fail("pattern_b: missing u32 >> u8 shift")
    if not any(types.get(s) == t_i8 and k == "IntToInt" for (d, s, t, k) in casts):
        return fail("pattern_b: missing i8 -> wider signed IntToInt cast")
    if not any(types.get(s) == t_u32 and k == "IntToInt" for (d, s, t, k) in casts):
        return fail("pattern_b: missing u32 -> wider signed IntToInt cast")
    if not any(t == t_f64 and k == "IntToFloat" for (d, s, t, k) in casts):
        return fail("pattern_b: missing IntToFloat cast to f64")

    # Body 2: Pattern C(idx: u8, off: isize, x: f64, i: i32, base: i64, u: u16) -> bool
    types, casts, binops, indexes = analyse(bodies[2])
    v = check_homogeneous(types, casts, binops, allow_usize_id_cast=True)
    if v:
        return fail("pattern_c: " + v)
    t_u8, t_isize, t_f64, t_i32, t_i64, t_u16 = (
        types[1], types[2], types[3], types[4], types[5], types[6]
    )
    if not any(types.get(s) == t_u8 and t == t_isize and k == "IntToInt" for (d, s, t, k) in casts):
        return fail("pattern_c: missing u8 -> isize IntToInt cast for coeff[idx + off]")
    if len(indexes) < 2:
        return fail("pattern_c: expected at least 2 array index projections, got %d" % len(indexes))
    usize_casts = [t for (d, s, t, k) in casts if k == "IntToInt" and types.get(s) == t_isize]
    if not usize_casts:
        return fail("pattern_c: missing isize -> usize cast for array index")
    t_usize = usize_casts[0]
    for idx_local in indexes:
        if types.get(idx_local) != t_usize:
            return fail("pattern_c: index local _%d has type %s, expected usize %s" % (idx_local, types.get(idx_local), t_usize))
    if not any(t == t_f64 and k == "FloatConvert" for (d, s, t, k) in casts):
        return fail("pattern_c: missing f32 -> f64 FloatConvert cast")
    if not any(types.get(s) == t_i32 and t == t_f64 and k == "IntToFloat" for (d, s, t, k) in casts):
        return fail("pattern_c: missing i32 -> f64 IntToFloat cast")
    if not any(types.get(s) == t_i64 and t == t_f64 and k == "IntToFloat" for (d, s, t, k) in casts):
        return fail("pattern_c: missing i64 -> f64 IntToFloat cast")
    if not any(op == ">" and types.get(a) == t_f64 and types.get(b) == t_f64 for (a, op, b, _) in binops):
        return fail("pattern_c: missing homogeneous f64 > f64 comparison")

    # Body 3: Pattern D(s64: i64, s32: i32, u16v: u16, b8: u8, s8: i8) -> i64
    types, casts, binops, _ = analyse(bodies[3])
    v = check_homogeneous(types, casts, binops)
    if v:
        return fail("pattern_d: " + v)
    t_i64 = types[1]
    for param_idx in (2, 3, 4, 5):
        if not any(types.get(s) == types[param_idx] and t == t_i64 and k == "IntToInt" for (d, s, t, k) in casts):
            return fail("pattern_d: missing IntToInt promotion from param _%d (%s) to i64 (%s)" % (param_idx, types[param_idx], t_i64))
    if sum(1 for (d, s, t, k) in casts if t == t_i64 and k == "IntToInt") < 5:
        return fail("pattern_d: expected >= 5 IntToInt promotion casts to i64")

    sys.stdout.buffer.write(b"MIR-MATRIX-GOLDEN OK\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
