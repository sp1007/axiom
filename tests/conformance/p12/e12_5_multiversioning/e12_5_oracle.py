#!/usr/bin/env python3
"""E12.5 conformance oracle (T479, SPEC-44 AXS-CPU-001..034):
Certifies:
  (A) Semantic equivalence across all @multiversion clones under
      --interp-cpu-features={sse2, sse4.1, avx, avx2,fma, default}, static dispatch
      (--target-feature=+avx2,+fma), and native x86-64 (-O0 and -O1) (ASIMD-74, REQ-SIMD-220).
  (B) CPUID/XGETBV simulated profile consistency across sse2, sse4.1, sse4.2, bmi2,
      avx, avx2+fma, avx512f, and default x86_64-v3, plus unknown feature rejection.
  (C) Oracle UB trap (exit 125, AX_UNSAFE_INTERP_UB) on unsupported @target_feature
      execution under sse2, sse4.1, and partial avx2 profiles (ASIMD-72, REQ-SIMD-218).
  (D) Static dispatch resolution when --target-feature is specified at compile time,
      reverse closure (--target-feature=+avx2,+fma,-fma), clone priority ordering in MIR/LIR,
      VZEROUPPER / CPUID / XGETBV machine-code bytes, and no implicit CPUID in ordinary functions
      (ASIMD-75, AXS-CPU-005, AXS-CPU-033..034).
"""
import os
import subprocess
import sys


def run_cmd(args, cwd):
    return subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=120,
    )


def write_ax(path, content):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def extract_section(text, header_prefix):
    idx = text.find(header_prefix)
    if idx < 0:
        return ""
    rest = text[idx:]
    nxt = rest.find("\n// fn ", 1)
    if nxt < 0:
        mb = rest.find("mir_body {")
        if mb >= 0:
            nxt = rest.find("\nmir_body {", mb + 1)
        if nxt < 0:
            lb = rest.find("lir_body {")
            if lb >= 0:
                nxt = rest.find("\nlir_body {", lb + 1)
    return rest[:nxt] if nxt > 0 else rest


# Program A: rich @multiversion semantic equivalence & Win64 ABI parity
MV_PARITY_SRC = r'''use std.simd.f32x8
use std.simd.f64x4
use std.simd.i32x4
use std.simd.i32x8
{EXTRA_USE}
@multiversion("sse4.1", "avx2", "fma,avx2")
pub fn f32_fma_kernel(a: f32x8, b: f32x8, c: f32x8) -> u32 {
    let v = a.fma(b, c)
    v.reduce_add().to_bits()
}

@multiversion("avx2,fma", "sse4.1", "default")
pub fn f64_fma_kernel(a: f64x4, b: f64x4, c: f64x4) -> u64 {
    let v = a.fma(b, c)
    v.reduce_add().to_bits()
}

@multiversion("avx2", "sse4.1")
pub fn i32_mixed_kernel(a: i32x4, b: i32x4, c: i32x8, d: i32x8) -> i32 {
    let p4 = (a * b).reduce_add()
    let p8 = (c + d).reduce_add() - (c - d).reduce_add()
    p4 + p8
}

@multiversion("avx2,fma", "sse4.1")
pub fn win64_six_arg_kernel(a: f32x8, b: f32x8, s: f32, bias: f32, k0: i32, k1: i32) -> f32x8 {
    a.fma(f32x8.splat(s), b) + f32x8.splat(bias + ((k0 - k1) as f32))
}

fn main() -> i32 {
    let a = f32x8.from_array([1.25f32, -2.5f32, 3.0f32, 0.5f32, -1.75f32, 4.0f32, 2.25f32, -0.5f32])
    let b = f32x8.from_array([2.0f32, 1.5f32, -0.5f32, 4.0f32, 2.0f32, -1.25f32, 0.5f32, 3.0f32])
    let c = f32x8.from_array([0.5f32, 1.0f32, 2.0f32, -1.0f32, 0.25f32, 3.0f32, -0.75f32, 1.5f32])
    let r32 = f32_fma_kernel(a, b, c)

    let da = f64x4.from_array([1.5f64, -2.25f64, 3.5f64, 0.75f64])
    let db = f64x4.from_array([2.0f64, 4.0f64, -1.0f64, 2.0f64])
    let dc = f64x4.from_array([0.25f64, 1.5f64, 2.0f64, -0.5f64])
    let r64 = f64_fma_kernel(da, db, dc)

    let ia = i32x4.from_array([7, -3, 5, 11])
    let ib = i32x4.from_array([2, 4, -2, 3])
    let ic = i32x8.from_array([10, 20, -5, 8, 12, -3, 9, 7])
    let id = i32x8.from_array([1, -2, 3, -4, 5, -6, 7, -8])
    let ri = i32_mixed_kernel(ia, ib, ic, id)

    let v6 = win64_six_arg_kernel(a, b, 2.0f32, 0.5f32, 9, 9)
    let r6 = v6.reduce_add().to_bits()

    print_int(r32 as i64)
    print(" ")
    print_int(r64 as i64)
    print(" ")
    print_int(ri as i64)
    print(" ")
    print_int(r6 as i64)
    print("\n")
    // ri = 25 + (-8) = 17; add 38 -> 55
    ri + 38
}
'''

# Program B: simulated CPUID/XGETBV profile probe
PROBE_SRC = r'''use std.arch.x86_64.cpuid_count
use std.arch.x86_64.xgetbv
use std.arch.detect.detected_feature_mask
use std.arch.detect.is_x86_feature_detected
use std.arch.detect.has_sse2
use std.arch.detect.has_sse41
use std.arch.detect.has_sse42
use std.arch.detect.has_popcnt
use std.arch.detect.has_bmi1
use std.arch.detect.has_bmi2
use std.arch.detect.has_avx
use std.arch.detect.has_avx2
use std.arch.detect.has_fma
use std.arch.detect.has_avx512f

fn main() -> i32 {
    let m = detected_feature_mask()
    let xcr0 = xgetbv(0u32)
    let l0 = cpuid_count(0u32, 0u32).eax
    let mut ok: i32 = 1
    if has_sse2() != is_x86_feature_detected("sse2") { ok = 0 }
    if has_sse41() != is_x86_feature_detected("sse4.1") { ok = 0 }
    if has_sse42() != is_x86_feature_detected("sse4.2") { ok = 0 }
    if has_popcnt() != is_x86_feature_detected("popcnt") { ok = 0 }
    if has_bmi1() != is_x86_feature_detected("bmi1") { ok = 0 }
    if has_bmi2() != is_x86_feature_detected("bmi2") { ok = 0 }
    if has_avx() != is_x86_feature_detected("avx") { ok = 0 }
    if has_avx2() != is_x86_feature_detected("avx2") { ok = 0 }
    if has_fma() != is_x86_feature_detected("fma") { ok = 0 }
    if has_avx512f() != is_x86_feature_detected("avx512f") { ok = 0 }
    print_int(m as i64)
    print(" ")
    print_int(xcr0 as i64)
    print(" ")
    print_int(l0 as i64)
    print("\n")
    if ok == 1 { 42 } else { 1 }
}
'''

# Program C: unsupported @target_feature("avx2,fma") oracle UB trap
TRAP_SRC = r'''@target_feature("avx2,fma")
fn needs_avx2_fma(x: i32) -> i32 {
    x + 19
}

fn main() -> i32 {
    unsafe { needs_avx2_fma(23) }
}
'''

# Program D1: single-clone @multiversion("sse4.1") for static dispatch with --target-feature=+sse4.1
MV_SSE41_ONLY_SRC = r'''use std.simd.i32x4
use std.arch.detect.detected_feature_mask

@multiversion("sse4.1")
pub fn mul_sum4(a: i32x4, b: i32x4) -> i32 {
    (a * b).reduce_add()
}

fn main() -> i32 {
    let _ = detected_feature_mask()
    let a = i32x4.from_array([3, 4, 5, 6])
    let b = i32x4.from_array([2, 1, 3, 2])
    // 6 + 4 + 15 + 12 = 37
    mul_sum4(a, b)
}
'''

# Program D2: ordinary function (must NEVER emit implicit CPUID 0f a2; AXS-CPU-005)
ORDINARY_FN_SRC = r'''pub fn plain_add(a: i32, b: i32) -> i32 {
    a + b * 3
}

fn main() -> i32 {
    plain_add(10, 11)
}
'''


def test_part_a_parity(compiler, std_root, tmp_dir, root):
    for variant, extra_use in [
        ("with_detect", "use std.arch.detect.detected_feature_mask\n"),
        ("no_detect", ""),
    ]:
        src = os.path.join(tmp_dir, f"e12_5_parity_{variant}.ax")
        write_ax(src, MV_PARITY_SRC.replace("{EXTRA_USE}", extra_use))

        outputs = {}
        # 1. --interp across sse2, sse4.1, avx, avx2,fma, and default x86_64-v3
        for label, extra_flags in [
            ("interp:sse2", ["--interp-cpu-features=sse2"]),
            ("interp:sse4.1", ["--interp-cpu-features=sse4.1"]),
            ("interp:avx", ["--interp-cpu-features=avx"]),
            ("interp:avx2,fma", ["--interp-cpu-features=avx2,fma"]),
            ("interp:default_v3", []),
            ("interp:static_avx2_fma", ["--target-feature=+avx2,+fma", "--interp-cpu-features=avx2,fma"]),
        ]:
            r = run_cmd([compiler, "run", "--interp", "--std-root", std_root] + extra_flags + [src], root)
            if r.returncode != 55:
                print(
                    f"FAIL Part A ({variant} {label}): rc={r.returncode} err={r.stderr.decode('utf-8', 'replace')}",
                    file=sys.stderr,
                )
                return False
            outputs[label] = r.stdout.decode("utf-8", errors="replace").strip()

        # 2. Native -O0 and -O1
        for opt_label, opt_flags in [("native-O0", []), ("native-O1", ["-O1"])]:
            exe = os.path.join(tmp_dir, f"e12_5_parity_{variant}_{opt_label}.exe")
            rb = run_cmd([compiler, "build", "--std-root", std_root] + opt_flags + [src, "-o", exe], root)
            if rb.returncode != 0:
                print(
                    f"FAIL Part A ({variant} build {opt_label}): rc={rb.returncode} err={rb.stderr.decode('utf-8', 'replace')}",
                    file=sys.stderr,
                )
                return False
            rr = run_cmd([exe], root)
            if rr.returncode != 55:
                print(f"FAIL Part A ({variant} run {opt_label}): rc={rr.returncode}", file=sys.stderr)
                return False
            outputs[opt_label] = rr.stdout.decode("utf-8", errors="replace").strip()

        # 3. Verify bit-identical outputs across every profile and execution mode
        ref = outputs["interp:sse2"]
        if not ref:
            print(f"FAIL Part A ({variant}): empty output", file=sys.stderr)
            return False
        for k, v in outputs.items():
            if v != ref:
                print(
                    f"FAIL Part A ({variant}): mismatch {k}={v!r} vs interp:sse2={ref!r}",
                    file=sys.stderr,
                )
                return False
    return True


def test_part_b_cpuid_profiles(compiler, std_root, tmp_dir, root):
    probe_ax = os.path.join(tmp_dir, "e12_5_probe.ax")
    write_ax(probe_ax, PROBE_SRC)

    # Expected (mask, xcr0, leaf0.eax) for each simulated profile per SPEC-44 AXS-CPU-001/002/023:
    # sse=0x1, sse2=0x2, sse3=0x4, ssse3=0x8, sse4.1=0x10, sse4.2=0x20, popcnt=0x40,
    # lzcnt=0x80, bmi1=0x100, bmi2=0x200, avx=0x400, avx2=0x800, fma=0x1000, avx512f=0x2000
    cases = [
        ("default_v3", [], "8191 7 7"),                       # 0x1FFF
        ("sse2", ["--interp-cpu-features=sse2"], "3 3 7"),    # 0x0003
        ("sse4.1", ["--interp-cpu-features=sse4.1"], "31 3 7"),       # 0x001F
        ("sse4.2", ["--interp-cpu-features=sse4.2"], "127 3 7"),      # 0x007F (implies popcnt)
        ("bmi2", ["--interp-cpu-features=bmi2"], "771 3 7"),          # 0x0303 (sse|sse2|bmi1|bmi2)
        ("avx", ["--interp-cpu-features=avx"], "1151 7 7"),           # 0x047F
        ("avx2,fma", ["--interp-cpu-features=avx2,fma"], "7295 7 7"), # 0x1C7F
        ("avx512f", ["--interp-cpu-features=avx512f"], "11391 231 7"),# 0x2C7F, xcr0=0xE7
    ]
    for name, flags, want in cases:
        r = run_cmd([compiler, "run", "--interp", "--std-root", std_root] + flags + [probe_ax], root)
        got = r.stdout.decode("utf-8", errors="replace").strip()
        if r.returncode != 42 or got != want:
            print(
                f"FAIL Part B ({name}): rc={r.returncode} got={got!r} want={want!r} err={r.stderr.decode('utf-8', 'replace')}",
                file=sys.stderr,
            )
            return False

    # Unknown feature in --interp-cpu-features must be rejected with AX_TARGET_UNKNOWN_FEATURE
    r_bad = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=nonexistent_isa", "--std-root", std_root, probe_ax], root)
    err_bad = (r_bad.stdout + r_bad.stderr).decode("utf-8", errors="replace")
    if r_bad.returncode == 0 or "AX_TARGET_UNKNOWN_FEATURE" not in err_bad:
        print(f"FAIL Part B (invalid flag): rc={r_bad.returncode} err={err_bad}", file=sys.stderr)
        return False
    return True


def test_part_c_oracle_traps(compiler, std_root, tmp_dir, root):
    trap_ax = os.path.join(tmp_dir, "e12_5_trap.ax")
    write_ax(trap_ax, TRAP_SRC)

    # Must trap (exit 125, AX_UNSAFE_INTERP_UB) when any required bit is absent
    for prof in ("sse2", "sse4.1", "avx2"):
        r = run_cmd([compiler, "run", "--interp", f"--interp-cpu-features={prof}", "--std-root", std_root, trap_ax], root)
        out = (r.stdout + r.stderr).decode("utf-8", errors="replace")
        if r.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in out:
            print(f"FAIL Part C (trap under {prof}): rc={r.returncode} out={out}", file=sys.stderr)
            return False

    # Must succeed when avx2,fma are present (23 + 19 = 42)
    r_ok = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=avx2,fma", "--std-root", std_root, trap_ax], root)
    if r_ok.returncode != 42:
        print(f"FAIL Part C (pass under avx2,fma): rc={r_ok.returncode} err={r_ok.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return False
    return True


def test_part_d_static_dispatch_and_mc(compiler, std_root, tmp_dir, root):
    mv_ax = os.path.join(tmp_dir, "e12_5_parity_with_detect.ax")
    sse41_ax = os.path.join(tmp_dir, "e12_5_sse41_only.ax")
    ord_ax = os.path.join(tmp_dir, "e12_5_ordinary.ax")
    write_ax(sse41_ax, MV_SSE41_ONLY_SRC)
    write_ax(ord_ax, ORDINARY_FN_SRC)

    # 1. Baseline MIR: 4 clones in descending priority order: avx2_fma > avx2 > sse4_1 > default
    r_mir = run_cmd([compiler, "inspect", "--emit=mir", "--std-root", std_root, mv_ax], root)
    mir_txt = r_mir.stdout.decode("utf-8", errors="replace")
    if r_mir.returncode != 0:
        print(f"FAIL Part D (emit=mir): rc={r_mir.returncode}", file=sys.stderr)
        return False

    h_disp = "// fn f32_fma_kernel [multiversion:dispatcher] target_features=sse,sse2"
    h_avx2_fma = "// fn f32_fma_kernel$mv$avx2_fma [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2,fma"
    h_avx2 = "// fn f32_fma_kernel$mv$avx2 [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2"
    h_sse41 = "// fn f32_fma_kernel$mv$sse4_1 [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1"
    h_def = "// fn f32_fma_kernel$mv$default [multiversion:clone] target_features=sse,sse2"
    for h in (h_disp, h_avx2_fma, h_avx2, h_sse41, h_def):
        if h not in mir_txt:
            print(f"FAIL Part D (baseline MIR missing): {h}", file=sys.stderr)
            return False
    if not (mir_txt.find(h_disp) < mir_txt.find(h_avx2_fma) < mir_txt.find(h_avx2) < mir_txt.find(h_sse41) < mir_txt.find(h_def)):
        print("FAIL Part D: descending priority order violated", file=sys.stderr)
        return False
    if "switchInt(" not in extract_section(mir_txt, h_disp):
        print("FAIL Part D: baseline dispatcher missing switchInt", file=sys.stderr)
        return False

    # 2. Static dispatch with --target-feature=+avx2,+fma: no switchInt in MIR, no branch in LIR,
    #    and running under --interp-cpu-features=sse2 traps (exit 125) proving runtime guard was eliminated.
    h_disp_st = "// fn f32_fma_kernel [multiversion:dispatcher] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2,fma"
    r_mir_st = run_cmd([compiler, "inspect", "--emit=mir", "--target-feature=+avx2,+fma", "--std-root", std_root, mv_ax], root)
    mir_st = r_mir_st.stdout.decode("utf-8", errors="replace")
    if r_mir_st.returncode != 0 or h_disp_st not in mir_st:
        print(f"FAIL Part D (static MIR): rc={r_mir_st.returncode}", file=sys.stderr)
        return False
    if "switchInt(" in extract_section(mir_st, h_disp_st):
        print("FAIL Part D: static dispatch failed to eliminate switchInt in MIR", file=sys.stderr)
        return False

    r_lir_st = run_cmd([compiler, "inspect", "--emit=lir", "--target-feature=+avx2,+fma", "--std-root", std_root, mv_ax], root)
    lir_st = r_lir_st.stdout.decode("utf-8", errors="replace")
    if r_lir_st.returncode != 0 or h_disp_st not in lir_st:
        print(f"FAIL Part D (static LIR): rc={r_lir_st.returncode}", file=sys.stderr)
        return False
    disp_lir_st = extract_section(lir_st, h_disp_st)
    if "branch " in disp_lir_st or "switch " in disp_lir_st:
        print(f"FAIL Part D: static dispatch left runtime branch in LIR\n{disp_lir_st}", file=sys.stderr)
        return False

    r_trap = run_cmd([compiler, "run", "--interp", "--target-feature=+avx2,+fma", "--interp-cpu-features=sse2", "--std-root", std_root, mv_ax], root)
    err_trap = (r_trap.stdout + r_trap.stderr).decode("utf-8", errors="replace")
    if r_trap.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in err_trap:
        print(f"FAIL Part D (static dispatch trap proof): rc={r_trap.returncode} out={err_trap}", file=sys.stderr)
        return False

    # 3. Reverse closure: --target-feature=+avx2,+fma,-fma drops fma, so f32_fma_kernel (top=avx2,fma)
    #    must KEEP runtime dispatch (switchInt present), and running under --interp-cpu-features=sse2
    #    must succeed via fallback instead of trapping on fma.
    r_mir_rev = run_cmd([compiler, "inspect", "--emit=mir", "--target-feature=+avx2,+fma,-fma", "--std-root", std_root, mv_ax], root)
    mir_rev = r_mir_rev.stdout.decode("utf-8", errors="replace")
    h_disp_rev = "// fn f32_fma_kernel [multiversion:dispatcher] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2"
    if r_mir_rev.returncode != 0 or h_disp_rev not in mir_rev:
        print(f"FAIL Part D (reverse-closure MIR): rc={r_mir_rev.returncode}", file=sys.stderr)
        return False
    if "switchInt(" not in extract_section(mir_rev, h_disp_rev):
        print("FAIL Part D: reverse-closure +avx2,+fma,-fma wrongly eliminated runtime dispatch", file=sys.stderr)
        return False

    # 4. Single-clone @multiversion("sse4.1") with --target-feature=+sse4.1 statically resolves to $mv$sse4_1.
    r_s41_mir = run_cmd([compiler, "inspect", "--emit=mir", "--target-feature=+sse4.1", "--std-root", std_root, sse41_ax], root)
    s41_mir = r_s41_mir.stdout.decode("utf-8", errors="replace")
    h_s41_disp = "// fn mul_sum4 [multiversion:dispatcher] target_features=sse,sse2,sse3,ssse3,sse4.1"
    if r_s41_mir.returncode != 0 or h_s41_disp not in s41_mir:
        print(f"FAIL Part D (sse4.1 static MIR): rc={r_s41_mir.returncode}", file=sys.stderr)
        return False
    if "switchInt(" in extract_section(s41_mir, h_s41_disp):
        print("FAIL Part D: sse4.1 static dispatch failed to eliminate switchInt", file=sys.stderr)
        return False
    r_s41_run = run_cmd([compiler, "run", "--interp", "--target-feature=+sse4.1", "--interp-cpu-features=sse4.1", "--std-root", std_root, sse41_ax], root)
    if r_s41_run.returncode != 37:
        print(f"FAIL Part D (sse4.1 static run): rc={r_s41_run.returncode}", file=sys.stderr)
        return False

    # 5. Machine-code checks (--emit=mc):
    #    - AVX2 clone emits VZEROUPPER (c5 f8 77)
    #    - Runtime detector (probe_ax) emits CPUID (0f a2) + XGETBV (0f 01 d0)
    #    - Ordinary non-multiversion function emits NO CPUID (0f a2) (AXS-CPU-005)
    r_mc_mv = run_cmd([compiler, "inspect", "--emit=mc", "--std-root", std_root, mv_ax], root)
    mc_mv = r_mc_mv.stdout.decode("utf-8", errors="replace").lower()
    if r_mc_mv.returncode != 0 or "c5 f8 77" not in mc_mv:
        print(f"FAIL Part D (VZEROUPPER c5 f8 77 missing in multiversion): rc={r_mc_mv.returncode}", file=sys.stderr)
        return False

    probe_ax = os.path.join(tmp_dir, "e12_5_probe.ax")
    r_mc_probe = run_cmd([compiler, "inspect", "--emit=mc", "--std-root", std_root, probe_ax], root)
    mc_probe = r_mc_probe.stdout.decode("utf-8", errors="replace").lower()
    if r_mc_probe.returncode != 0 or "0f a2" not in mc_probe or "0f 01 d0" not in mc_probe:
        print(f"FAIL Part D (CPUID/XGETBV bytes missing in probe): rc={r_mc_probe.returncode}", file=sys.stderr)
        return False

    r_mc_ord = run_cmd([compiler, "inspect", "--emit=mc", "--std-root", std_root, ord_ax], root)
    mc_ord = r_mc_ord.stdout.decode("utf-8", errors="replace").lower()
    if r_mc_ord.returncode != 0 or "0f a2" in mc_ord:
        print(f"FAIL Part D (ordinary fn must not emit implicit CPUID): rc={r_mc_ord.returncode}", file=sys.stderr)
        return False

    return True


def main():
    if len(sys.argv) < 4:
        print("usage: e12_5_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = sys.argv[1]
    tmp_dir = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")
    os.makedirs(tmp_dir, exist_ok=True)

    if not test_part_a_parity(compiler, std_root, tmp_dir, root):
        return 1
    if not test_part_b_cpuid_profiles(compiler, std_root, tmp_dir, root):
        return 1
    if not test_part_c_oracle_traps(compiler, std_root, tmp_dir, root):
        return 1
    if not test_part_d_static_dispatch_and_mc(compiler, std_root, tmp_dir, root):
        return 1

    print("E12_5-CONFORMANCE-ORACLE-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
