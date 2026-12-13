#!/usr/bin/env python3
"""QA adversarial edge tests for T477 (SPEC-44 AXS-CPU-020..023):
- Target-gated std.arch.x86_64 intrinsics (vpaddd_256, vfmadd213_ps256) trap under --interp-cpu-features
- Reverse closure (--interp-cpu-features=avx2,-avx)
- Baseline removal rejection (-sse, -sse2 -> AX_TARGET_UNKNOWN_FEATURE)
- Space-separated and singular --interp-cpu-feature forms
- Stop-parsing boundary `--` ignores `--interp-cpu-features=bogus` after `--`
- Non-zero XCR (`xgetbv(1)`) and non-zero leaf-7 subleaf (`cpuid_count(7, 1)`)
- Native --emit=mc at both -O0 and -O1 contains CPUID (0f a2) and XGETBV (0f 01 d0)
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


PROBE_EDGES_SRC = r'''use std.arch.x86_64.cpuid_count
use std.arch.x86_64.xgetbv
use std.arch.detect.detected_feature_mask

fn main() -> i32 {
    let m = detected_feature_mask()
    let x0 = xgetbv(0u32)
    let x1 = xgetbv(1u32)
    let l7s1 = cpuid_count(7u32, 1u32)
    print_int(m as i64)
    print("\n")
    print_int(x0 as i64)
    print("\n")
    print_int(x1 as i64)
    print("\n")
    print_int((l7s1.eax | l7s1.ebx | l7s1.ecx | l7s1.edx) as i64)
    print("\n")
    0
}
'''

INTRINSIC_AVX2_SRC = r'''use std.simd.i32x8
use std.arch.x86_64.vpaddd_256

fn main() -> i32 {
    let a = i32x8.from_array([1, 2, 3, 4, 5, 6, 7, 8])
    let b = i32x8.from_array([10, 0, 0, 0, 0, 0, 0, 0])
    let r = unsafe { vpaddd_256(a, b) }
    r.extract(0usize)
}
'''

INTRINSIC_FMA_SRC = r'''use std.simd.f32x8
use std.arch.x86_64.vfmadd213_ps256

fn main() -> i32 {
    let a = f32x8.from_array([2.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32])
    let b = f32x8.from_array([5.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32])
    let c = f32x8.from_array([3.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32])
    let r = unsafe { vfmadd213_ps256(a, b, c) }
    r.extract(0usize) as i32
}
'''

MC_SRC = r'''use std.arch.x86_64.cpuid_count
use std.arch.x86_64.xgetbv

fn main() -> i32 {
    let r = cpuid_count(0u32, 0u32)
    let x = xgetbv(0u32)
    ((r.eax as u64 + x) & 0x7Fu64) as i32
}
'''


def main():
    if len(sys.argv) < 4:
        print("usage: qa_interp_cpu_features_edges.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = sys.argv[1]
    tmp_dir = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")
    os.makedirs(tmp_dir, exist_ok=True)

    probe_ax = os.path.join(tmp_dir, "probe_edges.ax")
    avx2_ax = os.path.join(tmp_dir, "intr_avx2.ax")
    fma_ax = os.path.join(tmp_dir, "intr_fma.ax")
    mc_ax = os.path.join(tmp_dir, "mc_edges.ax")
    write_ax(probe_ax, PROBE_EDGES_SRC)
    write_ax(avx2_ax, INTRINSIC_AVX2_SRC)
    write_ax(fma_ax, INTRINSIC_FMA_SRC)
    write_ax(mc_ax, MC_SRC)

    # 1. Reverse closure: avx2,-avx clears avx and avx2, leaving sse..popcnt (0x7F = 127), xcr0 = 3, x1 = 0, l7s1 = 0
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=avx2,-avx", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 0 or out != ["127", "3", "0", "0"]:
        print(f"FAIL reverse closure avx2,-avx: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 2. Space-separated and singular --interp-cpu-feature forms
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features", "sse2", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 0 or out != ["3", "3", "0", "0"]:
        print(f"FAIL space-separated form: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-feature=sse2", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 0 or out != ["3", "3", "0", "0"]:
        print(f"FAIL singular form: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 3. Disallowed baseline removal (-sse2, -sse) -> AX_TARGET_UNKNOWN_FEATURE
    for bad in ("-sse2", "-sse"):
        p = run_cmd([compiler, "run", "--interp", f"--interp-cpu-features={bad}", "--std-root", std_root, probe_ax], root)
        err = p.stderr.decode("utf-8", errors="replace")
        if p.returncode == 0 or "AX_TARGET_UNKNOWN_FEATURE" not in err:
            print(f"FAIL baseline removal {bad}: rc={p.returncode} err={err}", file=sys.stderr)
            return 1

    # 4. Stop-parsing boundary `--`: `--interp-cpu-features=bogus` after `--` is a program arg, not a compiler flag
    p = run_cmd([compiler, "run", "--interp", "--std-root", std_root, probe_ax, "--", "--interp-cpu-features=bogus_isa"], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 0 or out != ["8191", "7", "0", "0"]:
        print(f"FAIL after -- boundary: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 5. Target-gated std.arch.x86_64 intrinsics trap with AX_UNSAFE_INTERP_UB (exit 125) when feature missing
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=sse2", "--std-root", std_root, avx2_ax], root)
    err = p.stderr.decode("utf-8", errors="replace")
    if p.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in err:
        print(f"FAIL vpaddd_256 trap under sse2: rc={p.returncode} err={err}", file=sys.stderr)
        return 1

    # Under avx2 (without fma): vpaddd_256 succeeds (exit 11), vfmadd213_ps256 traps (exit 125)
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=avx2", "--std-root", std_root, avx2_ax], root)
    if p.returncode != 11:
        print(f"FAIL vpaddd_256 under avx2: rc={p.returncode} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=avx2", "--std-root", std_root, fma_ax], root)
    err = p.stderr.decode("utf-8", errors="replace")
    if p.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in err:
        print(f"FAIL vfmadd213_ps256 trap under avx2 (no fma): rc={p.returncode} err={err}", file=sys.stderr)
        return 1

    # Under avx2,fma: vfmadd213_ps256 succeeds (2*5+3 = 13)
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=avx2,fma", "--std-root", std_root, fma_ax], root)
    if p.returncode != 13:
        print(f"FAIL vfmadd213_ps256 under avx2,fma: rc={p.returncode} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 6. Native --emit=mc at both -O0 and -O1 contains CPUID (0f a2) and XGETBV (0f 01 d0)
    for opt in ("-O0", "-O1"):
        p = run_cmd([compiler, "inspect", "--emit=mc", opt, "--std-root", std_root, mc_ax], root)
        mc_out = p.stdout.decode("utf-8", errors="replace").lower()
        if p.returncode != 0 or "0f a2" not in mc_out or "0f 01 d0" not in mc_out:
            print(f"FAIL native mc bytes ({opt}): rc={p.returncode}\n{mc_out[:2000]}\nerr={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
            return 1

    print("T477-QA-EDGES-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
