#!/usr/bin/env python3
"""Oracle test for T477: --interp-cpu-features deterministic CPUID/XGETBV simulation,
unsupported-feature UB trap (exit 125), invalid flag diagnostic, and native CPUID/XGETBV bytes.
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


PROBE_SRC = r'''use std.arch.x86_64.cpuid_count
use std.arch.x86_64.xgetbv
use std.arch.detect.detected_feature_mask
use std.arch.detect.is_x86_feature_detected
use std.arch.detect.has_sse2
use std.arch.detect.has_sse41
use std.arch.detect.has_bmi1
use std.arch.detect.has_avx
use std.arch.detect.has_avx2
use std.arch.detect.has_fma
use std.arch.detect.has_avx512f

fn main() -> i32 {
    let m = detected_feature_mask()
    let xcr0 = xgetbv(0u32)
    let l0 = cpuid_count(0u32, 0u32)
    print_int(m as i64)
    print("\n")
    print_int(xcr0 as i64)
    print("\n")
    print_int(l0.eax as i64)
    print("\n")
    let mut flags: i32 = 0
    if has_sse2() && is_x86_feature_detected("sse2") { flags = flags | 1 }
    if has_sse41() && is_x86_feature_detected("sse4.1") { flags = flags | 2 }
    if has_bmi1() && is_x86_feature_detected("bmi1") { flags = flags | 4 }
    if has_avx() && is_x86_feature_detected("avx") { flags = flags | 8 }
    if has_avx2() && is_x86_feature_detected("avx2") { flags = flags | 16 }
    if has_fma() && is_x86_feature_detected("fma") { flags = flags | 32 }
    if has_avx512f() && is_x86_feature_detected("avx512f") { flags = flags | 64 }
    flags
}
'''

TRAP_SRC = r'''@target_feature("avx2")
fn needs_avx2(x: i32) -> i32 {
    x + 7
}

fn main() -> i32 {
    unsafe { needs_avx2(35) }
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
        print("usage: interp_cpu_features_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = sys.argv[1]
    tmp_dir = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")
    os.makedirs(tmp_dir, exist_ok=True)

    probe_ax = os.path.join(tmp_dir, "probe.ax")
    trap_ax = os.path.join(tmp_dir, "trap.ax")
    mc_ax = os.path.join(tmp_dir, "mc_check.ax")
    write_ax(probe_ax, PROBE_SRC)
    write_ax(trap_ax, TRAP_SRC)
    write_ax(mc_ax, MC_SRC)

    # 1. Default --interp profile (x86_64-v3: 0x1FFF = 8191, xcr0 = 7, leaf0.eax = 7, flags = 63)
    p = run_cmd([compiler, "run", "--interp", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 63 or out != ["8191", "7", "7"]:
        print(f"FAIL default profile: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 2. --interp-cpu-features=sse2 (mask = 0x3 = 3, xcr0 = 3, leaf0.eax = 7, flags = 1)
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=sse2", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 1 or out != ["3", "3", "7"]:
        print(f"FAIL sse2 profile: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 3. --interp-cpu-features=sse2,sse4.1,avx,avx2,fma (mask = 0x1C7F = 7295, xcr0 = 7, flags = 1|2|8|16|32 = 59)
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=sse2,sse4.1,avx,avx2,fma", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 59 or out != ["7295", "7", "7"]:
        print(f"FAIL avx2+fma profile: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 4. --interp-cpu-features=avx512f (mask = 0x2C7F = 11391, xcr0 = 0xE7 = 231, flags = 1|2|8|16|64 = 91)
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=avx512f", "--std-root", std_root, probe_ax], root)
    out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
    if p.returncode != 91 or out != ["11391", "231", "7"]:
        print(f"FAIL avx512f profile: rc={p.returncode} out={out} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 5. Oracle trap on unsupported @target_feature("avx2") call under --interp-cpu-features=sse2 (exit 125, AX_UNSAFE_INTERP_UB)
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=sse2", "--std-root", std_root, trap_ax], root)
    err = p.stderr.decode("utf-8", errors="replace")
    if p.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in err:
        print(f"FAIL unsupported-feature trap: rc={p.returncode} err={err}", file=sys.stderr)
        return 1

    # 5b. Same trap_ax succeeds under default profile (avx2 enabled -> returns 42)
    p = run_cmd([compiler, "run", "--interp", "--std-root", std_root, trap_ax], root)
    if p.returncode != 42:
        print(f"FAIL default avx2 call: rc={p.returncode} err={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    # 6. Unknown feature in --interp-cpu-features rejected with AX_TARGET_UNKNOWN_FEATURE
    p = run_cmd([compiler, "run", "--interp", "--interp-cpu-features=bogus_isa", "--std-root", std_root, probe_ax], root)
    err = p.stderr.decode("utf-8", errors="replace")
    if p.returncode == 0 or "AX_TARGET_UNKNOWN_FEATURE" not in err:
        print(f"FAIL invalid --interp-cpu-features: rc={p.returncode} err={err}", file=sys.stderr)
        return 1

    # 7. Native --emit=mc contains exact CPUID (`0f a2`) and XGETBV (`0f 01 d0`) bytes.
    p = run_cmd([compiler, "inspect", "--emit=mc", "--std-root", std_root, mc_ax], root)
    mc_out = p.stdout.decode("utf-8", errors="replace").lower()
    if p.returncode != 0 or "0f a2" not in mc_out or "0f 01 d0" not in mc_out:
        print(f"FAIL native mc bytes: rc={p.returncode}\n{mc_out[:2000]}\nerr={p.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    print("T477-ARCH-DETECT-ORACLE-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
