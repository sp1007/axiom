#!/usr/bin/env python3
"""T799h: the ownership verifier keeps one state byte per local and block and merges the rows by 8-byte words.

Three checks; every expected result is written here by hand, not taken from a compiler:

  mir     generated .mir bodies with one broken local (first, last, at a word border) among 1, 2, 7, 8, 9, 63, 64 and
          65 locals, given to `{compiler} check`: exactly the expected codes, and none for the sound bodies.
  rows    the row routines cut out of compiler/verify/verifier.ax against byte-by-byte routines on random rows
          (every byte value, lengths 1..80), run natively and in the interpreter.
  interp  a selection of the same bodies, verified by the verifier compiled from the current sources and run by the
          interpreter (`run --interp`).
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))

UAM = "AX_VERIFY_USE_AFTER_MOVE"
MISSING = "AX_VERIFY_MISSING_DROP"
DOUBLE = "AX_VERIFY_DOUBLE_DROP"
UNINIT = "AX_VERIFY_UNINIT_USE"

LOCAL_COUNTS = (1, 2, 7, 8, 9, 63, 64, 65)


def body(n, blocks, flag=None):
    """n locals: _0 returns, the others own a value (type#10 counts as droppable in a .mir file); `flag` is a bool."""
    lines = ["mir_body {", "    let mut _0: type#1;"]
    for j in range(1, n):
        lines.append("    let %s_%d: type#%d;" % ("mut " if j == flag else "", j, 4 if j == flag else 10))
    for i, block in enumerate(blocks):
        lines.append("    bb%d: {" % i)
        lines += ["        " + s for s in block]
        lines.append("    }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def init(js):
    return ["_%d = const 0;" % j for j in js]


def drop(js):
    return ["drop(_%d);" % j for j in js]


def jump(t):
    return "goto -> bb%d;" % t


def branch(a, b):
    return "switchInt(const 1) -> [0: bb%d, otherwise: bb%d];" % (a, b)


def one_local_cases():
    ret = ["return;"]
    yield "n1_ok", body(1, [["_0 = const 0;"] + ret]), []
    yield "n1_double_drop", body(1, [["_0 = const 0;", "drop(_0);", "drop(_0);"] + ret]), [DOUBLE, UAM]  # the return value is gone


def local_cases(n, k):
    """Bodies where only local k can be wrong; the other droppable locals are sound."""
    every = list(range(1, n))
    rest = [j for j in every if j != k]
    ret = "return;"
    tag = "n%d_k%d_" % (n, k)
    # straight line
    yield tag + "ok", body(n, [init(every) + drop(every) + [ret]]), []
    yield tag + "missing_drop", body(n, [init(every) + drop(rest) + [ret]]), [MISSING]
    yield tag + "double_drop", body(n, [init(every) + drop(every) + drop([k]) + [ret]]), [DOUBLE]
    yield tag + "use_after_move", body(
        n, [init(every) + ["_0 = move _%d;" % k, "_0 = move _%d;" % k] + drop(rest) + [ret]]), [UAM]
    yield tag + "overwrite", body(n, [init(every) + init([k]) + drop(every) + [ret]]), [MISSING]
    # two paths that join: k is moved on one of them only
    join = [["_0 = move _%d;" % k, jump(3)], [jump(3)]]
    yield tag + "join_moved", body(
        n, [init(every) + [branch(1, 2)]] + join + [["_0 = move _%d;" % k] + drop(rest) + [ret]]), [UAM]
    yield tag + "join_drop_after_move", body(
        n, [init(every) + [branch(1, 2)]] + join + [drop(every) + [ret]]), [DOUBLE]
    yield tag + "join_dropped_on_one", body(
        n, [init(every) + [branch(1, 2)], drop([k]) + [jump(3)], [jump(3)], drop(rest) + [ret]]), [MISSING]
    # a loop: the move reaches its own block again over the back edge
    yield tag + "loop_move", body(
        n, [init(every) + [jump(1)], ["_0 = move _%d;" % k, branch(1, 2)], drop(rest) + [ret]]), [UAM]
    # the moved state crosses the loop head only on the second round
    yield tag + "loop_carried", body(
        n, [init(every) + [jump(1)], [branch(4, 2)], ["_0 = move _%d;" % k, jump(3)], [jump(1)],
            drop(rest) + [ret]]), [UAM, MISSING]
    # storage ends: only the ownership states see it (the init pass of `verify_mir` never clears a bit)
    dead = ["StorageDead(_%d);" % k]
    yield tag + "use_after_dead", body(
        n, [init(every) + drop(every) + dead + ["_0 = move _%d;" % k, ret]]), [UNINIT]
    yield tag + "join_dead", body(
        n, [init(every) + drop(every) + [branch(1, 2)], dead + [jump(3)], [jump(3)],
            ["_0 = move _%d;" % k, ret]]), [UNINIT, UAM]
    # an unreachable block with a broken local adds nothing to the block it jumps to
    yield tag + "unreachable", body(
        n, [init(every) + [jump(2)], ["_0 = move _%d;" % k, jump(2)], drop(every) + [ret]]), []


def flag_cases(n, k, f):
    """k is initialised on one path only and dropped under the drop flag f (the masked edges of a switch)."""
    rest = [j for j in range(1, n) if j not in (k, f)]
    tag = "n%d_k%d_f%d_" % (n, k, f)

    def make(arms, guarded):
        return body(n, [
            init(rest) + [branch(1, 2)],
            ["_%d = const false;" % f, jump(3)],
            ["_%d = const 0;" % k, "_%d = const true;" % f, jump(3)],
            ["switchInt(copy _%d) -> [0: bb%d, otherwise: bb%d];" % ((f,) + arms)],
            (drop([k]) if guarded else []) + [jump(5)],
            drop(rest) + ["return;"],
        ], flag=f)

    yield tag + "ok", make((5, 4), True), []
    yield tag + "no_drop", make((5, 4), False), [MISSING]
    yield tag + "arms_swapped", make((4, 5), True), [MISSING]


def positions(n):
    return sorted({p for p in (1, 7, 8, 9, 63, 64, n - 1) if 1 <= p < n})


def all_cases():
    cases = list(one_local_cases())
    for n in LOCAL_COUNTS[1:]:
        for k in positions(n):
            cases += list(local_cases(n, k))
            if n >= 3:
                for f in sorted({1 if k != 1 else 2, n - 1 if k != n - 1 else n - 2}):
                    cases += list(flag_cases(n, k, f))
    return cases


def run(cmd, timeout):
    return subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def check_mir(compiler, std_root, tmp):
    failures = []
    cases = all_cases()
    for name, text, expected in cases:
        path = os.path.join(tmp, name + ".mir")
        write(path, text)
        res = run([compiler, "check", path, "--std-root", std_root], 120)
        out = (res.stdout + res.stderr).decode("utf-8", "replace")
        got = re.findall(r"(?:error|warning)\[(AX_[A-Z0-9_]+)\]", out)
        if sorted(got) != sorted(expected) or res.returncode != (1 if expected else 0):
            failures.append("%s: expected %s, got %s (exit %d)" % (name, expected, got, res.returncode))
    return len(cases), failures


ROWS_MAIN = """
@intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }

fn old_or(dst: *mut u8, src: *const u8, count: usize) -> bool {
    let mut any_changed = false;
    let mut l: usize = 0;
    while l < count {
        let old_v = unsafe { *(dst + l) };
        let new_v = old_v | (unsafe { *(src + l) });
        if new_v != old_v {
            unsafe { *(dst + l) = new_v; }
            any_changed = true;
        }
        l = l + 1;
    }
    any_changed
}

fn next(seed: u64) -> u64 {
    let x = seed ^ (seed << 13u64);
    let y = x ^ (x >> 7u64);
    y ^ (y << 17u64)
}

fn main() -> i32 {
    let mut heap: [256]u64 = [0u64; 256];
    let base = unsafe { (address_of(heap) as usize) as *mut u8 };
    let a = base;
    let b = unsafe { base + 256 };
    let a2 = unsafe { base + 512 };
    let c = unsafe { base + 768 };
    let mut seed: u64 = 88172645463325252u64;
    let mut round: usize = 0;
    let mut changed_rounds: usize = 0;
    let mut empty_rounds: usize = 0;
    while round < @ROUNDS@ {
        let lc: usize = 1 + (round % 80);
        let stride = verify_row_stride(lc);
        if stride < lc || stride >= lc + 8 || stride % 8 != 0 {
            return 2;
        }
        verify_row_zero(a, stride);
        verify_row_zero(b, stride);
        verify_row_zero(a2, stride);
        // round % 4: random, nothing new in the source, one byte, all empty
        let shape = round % 4;
        let mut i: usize = 0;
        while i < lc {
            seed = next(seed);
            let x: u8 = if shape == 0 || shape == 1 { (seed % 256u64) as u8 } else { 0u8 };
            seed = next(seed);
            let y: u8 = if shape == 0 { (seed % 256u64) as u8 } else if shape == 1 { x & ((seed % 256u64) as u8) } else { 0u8 };
            unsafe {
                *(a + i) = x;
                *(b + i) = y;
                *(a2 + i) = x;
            }
            i = i + 1;
        }
        if shape == 2 {
            seed = next(seed);
            unsafe { *(b + ((seed % (lc as u64)) as usize)) = ((seed >> 32u64) % 255u64) as u8 + 1u8; }
        }
        let mut any_b = false;
        let mut j: usize = 0;
        while j < lc {
            if unsafe { *(b + j) } != 0u8 {
                any_b = true;
            }
            j = j + 1;
        }
        // load: copies every byte and reports whether the row holds a state
        verify_row_zero(c, stride + 8);
        unsafe { *(c + stride) = 90u8; }
        if verify_row_load(c, b, stride) != any_b {
            return 3;
        }
        let mut m: usize = 0;
        while m < stride {
            if unsafe { *(c + m) } != unsafe { *(b + m) } {
                return 4;
            }
            m = m + 1;
        }
        if unsafe { *(c + stride) } != 90u8 {
            return 5;
        }
        if !any_b {
            empty_rounds = empty_rounds + 1;
        }
        // merge: the same bytes and the same answer as byte by byte
        let new_changed = verify_row_or(a, b, stride);
        if new_changed != old_or(a2, b, lc) {
            return 6;
        }
        if new_changed {
            changed_rounds = changed_rounds + 1;
        }
        let mut t: usize = 0;
        while t < stride {
            if unsafe { *(a + t) } != unsafe { *(a2 + t) } {
                return 7;
            }
            t = t + 1;
        }
        round = round + 1;
    }
    if changed_rounds == 0 || changed_rounds == round || empty_rounds == 0 {
        return 8;
    }
    let pushed = push_rounds();
    if pushed != 0 {
        return pushed;
    }
    print("rows ok\\n");
    42
}
"""


def row_functions():
    with open(os.path.join(ROOT, "compiler", "verify", "verifier.ax"), encoding="utf-8") as fh:
        src = fh.read()
    found = []
    for name in ("verify_row_stride", "verify_row_zero", "verify_row_load", "verify_row_or",
                 "verify_own_push_target", "verify_own_push_target_masked"):
        m = re.search(r"^fn %s\(.*?^\}\n" % name, src, re.M | re.S)
        if m is None:
            raise SystemExit("verify_rows: %s is missing in compiler/verify/verifier.ax" % name)
        found.append(m.group(0))
    return "\n".join(found)


PUSH_MAIN = """
fn mir_mul_usize(a: usize, b: usize) -> usize {
    a * b
}

// the edge push as it was: byte by byte, the state of local `v` replaced by `v_masked`
fn old_push(dst: *mut u8, cur: *const u8, lc: usize, v: usize, v_masked: u8) -> bool {
    let mut any_changed = false;
    let mut l: usize = 0;
    while l < lc {
        let p_st: u8 = if l == v { v_masked } else { unsafe { *(cur + l) } };
        let old_v = unsafe { *(dst + l) };
        let new_v = old_v | p_st;
        if new_v != old_v {
            unsafe { *(dst + l) = new_v; }
            any_changed = true;
        }
        l = l + 1;
    }
    any_changed
}

fn push_rounds() -> i32 {
    let mut heap: [64]u64 = [0u64; 64];
    let base = unsafe { (address_of(heap) as usize) as *mut u8 };
    let cur = base;
    let ref_row = unsafe { base + 80 };
    let bb_in = unsafe { base + 160 };
    let mut dirty: [3]u8 = [0u8; 3];
    let dirty_p = unsafe { (address_of(dirty) as usize) as *mut u8 };
    let mut seed: u64 = 2463534242u64;
    let mut round: usize = 0;
    while round < @ROUNDS@ {
        let lc: usize = 1 + (round % 80);
        let stride = verify_row_stride(lc);
        verify_row_zero(cur, stride);
        verify_row_zero(ref_row, stride);
        verify_row_zero(bb_in, stride * 3);
        let tgt = unsafe { bb_in + stride };
        let mut i: usize = 0;
        while i < lc {
            seed = next(seed);
            unsafe {
                *(cur + i) = (seed % 128u64) as u8;
                *(tgt + i) = ((seed >> 16u64) % 128u64) as u8;
                *(ref_row + i) = ((seed >> 16u64) % 128u64) as u8;
            }
            i = i + 1;
        }
        seed = next(seed);
        let v = (seed % (lc as u64)) as usize;
        let v_masked = ((seed >> 32u64) % 128u64) as u8;
        let before = unsafe { *(cur + v) };
        unsafe { *(dirty_p + 1) = 0u8; }
        let got = verify_own_push_target_masked(bb_in, dirty_p, cur, 3, stride, 1, v, v_masked);
        if got != old_push(ref_row, cur as *const u8, lc, v, v_masked) {
            return 9;
        }
        if unsafe { *(cur + v) } != before {
            return 10;
        }
        if (unsafe { *(dirty_p + 1) } != 0u8) != got {
            return 11;
        }
        let mut t: usize = 0;
        while t < stride * 3 {
            let want: u8 = if t >= stride && t < stride * 2 { unsafe { *(ref_row + (t - stride)) } } else { 0u8 };
            if unsafe { *(bb_in + t) } != want {
                return 12;
            }
            t = t + 1;
        }
        // block 0 is the entry and block 3 does not exist: nothing is written
        if verify_own_push_target(bb_in, dirty_p, cur as *const u8, 3, stride, 0) ||
           verify_own_push_target(bb_in, dirty_p, cur as *const u8, 3, stride, 3) {
            return 13;
        }
        round = round + 1;
    }
    0
}
"""


def check_program(compiler, std_root, tmp, name, source, interp_flags, expected, native):
    path = os.path.join(tmp, name + ".ax")
    write(path, source)
    failures = []
    runs = [("interp", [compiler, "run", "--interp", path, "--std-root", std_root] + interp_flags)]
    if native:
        for opt in ("-O0", "-O1"):
            exe = os.path.join(tmp, name + opt + (".exe" if os.name == "nt" else ""))
            res = run([compiler, "build", path, "-o", exe, opt, "--std-root", std_root], 600)
            if res.returncode != 0:
                failures.append("%s %s: build failed: %s" % (name, opt, res.stderr.decode("utf-8", "replace")[:800]))
            else:
                runs.append(("native " + opt, [exe]))
    for label, cmd in runs:
        res = run(cmd, 600)
        out = res.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        if res.returncode != 42 or out != expected:
            failures.append("%s %s: exit %d, stdout %r, stderr %s" % (
                name, label, res.returncode, out[:400], res.stderr.decode("utf-8", "replace")[:800]))
    return failures


def interp_selection():
    """Every kind at a few sizes: one word, the last byte of a word, the first byte of the next, the ninth word."""
    wanted = {"n8_k7_", "n9_k8_", "n65_k64_"}
    return [c for c in all_cases() if c[0].startswith("n1_") or any(c[0].startswith(w) for w in wanted)]


def interp_source(cases):
    sys.path.insert(0, os.path.join(ROOT, "tests", "selfhost"))
    sys.path.insert(0, os.path.join(ROOT, "tests", "selfhost", "verify"))
    import gen_verify_tests as gen

    codes = [UAM, MISSING, DOUBLE, UNINIT]
    blobs = [c[1].encode("utf-8") for c in cases]
    data, offs = gen.pack_blobs(blobs)
    # per case: the number of diagnostics of each code, packed into one number
    want = [sum(100 ** codes.index(x) for x in c[2]) for c in cases]
    main = [
        "",
        "module main",
        "",
        "use compiler.kernel.arena.arena_new",
        "use compiler.kernel.arena.arena_alloc_raw",
        "use compiler.kernel.interner.StrView",
        "use compiler.diag.code.%s" % UAM,
        "use compiler.diag.code.%s" % MISSING,
        "use compiler.diag.code.%s" % DOUBLE,
        "use compiler.diag.code.%s" % UNINIT,
        "use compiler.diag.emitter.DiagSink",
        "use compiler.diag.emitter.diag_sink_init",
        "use compiler.diag.emitter.diag_sink_free",
        "use compiler.diag.emitter.Diagnostic",
        "use compiler.verify.verifier.verify_mir_text",
        "",
        gen.byte_table("ROW_DATA", data),
        gen.u32_table("ROW_OFF", offs),
        gen.u32_table("ROW_WANT", want),
        "",
        "@intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }",
        "",
        "@intrinsic fn size_of<T>() -> usize { 0 }",
        "@intrinsic fn align_of<T>() -> usize { 0 }",
        "",
        "unsafe fn row_diag_at(base: *mut Diagnostic, idx: usize) -> *mut Diagnostic {",
        "    ((base as usize) + idx * size_of<Diagnostic>()) as *mut Diagnostic",
        "}",
        "",
        "fn main() -> i32 {",
        "    let mut sink_arena = arena_new();",
        "    let sink = unsafe { arena_alloc_raw(mut_view(sink_arena), size_of<DiagSink>(), align_of<DiagSink>()) as *mut DiagSink };",
        "    let base = unsafe { address_of(ROW_DATA) as *const u8 };",
        "    let mut i: usize = 0;",
        "    while i < %d {" % len(cases),
        "        diag_sink_init(unsafe { mut_view(*sink) });",
        "        let from = ROW_OFF[i] as usize;",
        "        let text = StrView { ptr: unsafe { base + from }, len: (ROW_OFF[i + 1] as usize) - from };",
        "        let _ = verify_mir_text(text, unsafe { mut_view(*sink) });",
        "        let mut got: u32 = 0u32;",
        "        let mut k: usize = 0;",
        "        while k < unsafe { (*sink).len } {",
        "            let code = unsafe { (*row_diag_at((*sink).diags, k)).code.v };",
        "            if code == %s {" % UAM,
        "                got = got + 1u32;",
        "            } else if code == %s {" % MISSING,
        "                got = got + 100u32;",
        "            } else if code == %s {" % DOUBLE,
        "                got = got + 10000u32;",
        "            } else if code == %s {" % UNINIT,
        "                got = got + 1000000u32;",
        "            } else {",
        "                got = got + 100000000u32;",
        "            }",
        "            k = k + 1;",
        "        }",
        "        if got != ROW_WANT[i] {",
        "            return 100 + (i as i32);",
        "        }",
        "        diag_sink_free(unsafe { mut_view(*sink) });",
        "        i = i + 1;",
        "    }",
        '    print("bodies ok\\n");',
        "    42",
        "}",
        "",
    ]
    return gen.PRELUDE + "\n" + gen.assemble_modules(gen.CORE_MODULES) + "\n" + "\n".join(main)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True)
    ap.add_argument("--std-root", default=os.path.join(ROOT, "std"))
    ap.add_argument("--tmp", required=True)
    ap.add_argument("--only", choices=("mir", "rows", "interp"))
    args = ap.parse_args()
    compiler = os.path.abspath(args.compiler)
    std_root = os.path.abspath(args.std_root)
    tmp = os.path.abspath(args.tmp)
    os.makedirs(tmp, exist_ok=True)
    failures = []
    done = []
    if args.only in (None, "mir"):
        count, failed = check_mir(compiler, std_root, tmp)
        failures += failed
        done.append("%d mir bodies" % count)
    if args.only in (None, "rows"):
        source = row_functions() + (ROWS_MAIN + PUSH_MAIN).replace("@ROUNDS@", "1600")
        failures += check_program(compiler, std_root, tmp, "rows", source, [], "rows ok\n", True)
        done.append("random rows")
    if args.only in (None, "interp"):
        cases = interp_selection()
        failures += check_program(compiler, std_root, tmp, "verify_interp", interp_source(cases),
                                  [], "bodies ok\n", False)
        done.append("%d bodies in the interpreter" % len(cases))
    if failures:
        print("FAIL verify_rows (%d)" % len(failures))
        for line in failures[:60]:
            print("  " + line)
        return 1
    print("OK verify_rows: " + ", ".join(done))
    return 0


if __name__ == "__main__":
    sys.exit(main())
