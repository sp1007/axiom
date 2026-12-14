#!/usr/bin/env python3
"""Oracle test for T478: bit-identical @multiversion parity across
--interp-cpu-features={sse2, sse4.1, avx2,fma}, static dispatch (--target-feature=+avx2,+fma),
and native x86-64 (-O0 and -O1), both with and without explicit `use std.arch.detect`.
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


PARITY_BODY = r'''use std.simd.f32x8
use std.simd.f64x4
use std.simd.i32x4
{EXTRA_USE}
@multiversion("avx2,fma", "sse4.1")
pub fn f32_kernel(a: f32x8, b: f32x8, c: f32x8) -> u32 {
    let v = a.fma(b, c)
    v.reduce_add().to_bits()
}

@multiversion("avx2,fma", "sse4.1")
pub fn f64_kernel(a: f64x4, b: f64x4, c: f64x4) -> u64 {
    let v = a.fma(b, c)
    v.reduce_add().to_bits()
}

@multiversion("avx2", "sse4.1")
pub fn i32_kernel(a: i32x4, b: i32x4) -> i32 {
    let v = a * b
    v.reduce_add()
}

fn main() -> i32 {
    let a = f32x8.from_array([1.25f32, -2.5f32, 3.0f32, 0.5f32, -1.75f32, 4.0f32, 2.25f32, -0.5f32])
    let b = f32x8.from_array([2.0f32, 1.5f32, -0.5f32, 4.0f32, 2.0f32, -1.25f32, 0.5f32, 3.0f32])
    let c = f32x8.from_array([0.5f32, 1.0f32, 2.0f32, -1.0f32, 0.25f32, 3.0f32, -0.75f32, 1.5f32])
    let r32 = f32_kernel(a, b, c)

    let da = f64x4.from_array([1.5f64, -2.25f64, 3.5f64, 0.75f64])
    let db = f64x4.from_array([2.0f64, 4.0f64, -1.0f64, 2.0f64])
    let dc = f64x4.from_array([0.25f64, 1.5f64, 2.0f64, -0.5f64])
    let r64 = f64_kernel(da, db, dc)

    let ia = i32x4.from_array([7, -3, 5, 11])
    let ib = i32x4.from_array([2, 4, -2, 3])
    let ri = i32_kernel(ia, ib)

    print_int(r32 as i64)
    print(" ")
    print_int(r64 as i64)
    print(" ")
    print_int(ri as i64)
    print("\n")
    // 14 - 12 - 10 + 33 = 25; add 17 -> 42
    ri + 17
}
'''


def main():
    if len(sys.argv) < 4:
        print("usage: multiversion_parity_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = sys.argv[1]
    tmp_dir = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")
    os.makedirs(tmp_dir, exist_ok=True)

    for variant, extra_use in [
        ("with_detect", "use std.arch.detect.detected_feature_mask\n"),
        ("no_detect", ""),
    ]:
        src_path = os.path.join(tmp_dir, f"parity_{variant}.ax")
        write_ax(src_path, PARITY_BODY.replace("{EXTRA_USE}", extra_use))

        outputs = {}
        # 1. --interp across sse2, sse4.1, avx2+fma
        for prof in ("sse2", "sse4.1", "avx2,fma"):
            r = run_cmd([compiler, "run", "--interp", f"--interp-cpu-features={prof}", "--std-root", std_root, src_path], root)
            if r.returncode != 42:
                print(f"FAIL {variant} interp({prof}): rc={r.returncode} err={r.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
                return 1
            outputs[f"interp:{prof}"] = r.stdout.decode("utf-8", errors="replace").strip()

        # 2. --interp with static dispatch (--target-feature=+avx2,+fma) under avx2,fma profile
        r = run_cmd([compiler, "run", "--interp", "--target-feature=+avx2,+fma", "--interp-cpu-features=avx2,fma", "--std-root", std_root, src_path], root)
        if r.returncode != 42:
            print(f"FAIL {variant} interp(static avx2,fma): rc={r.returncode} err={r.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
            return 1
        outputs["interp:static_avx2_fma"] = r.stdout.decode("utf-8", errors="replace").strip()

        # 3. Verify static dispatch actually bypassed runtime guard: under --interp-cpu-features=sse2
        #    with --target-feature=+avx2,+fma, entering the avx2,fma clone must trap (exit 125).
        r_trap = run_cmd([compiler, "run", "--interp", "--target-feature=+avx2,+fma", "--interp-cpu-features=sse2", "--std-root", std_root, src_path], root)
        err_trap = (r_trap.stdout + r_trap.stderr).decode("utf-8", errors="replace")
        if r_trap.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in err_trap:
            print(f"FAIL {variant} static-dispatch trap proof: rc={r_trap.returncode} out={err_trap}", file=sys.stderr)
            return 1

        # 4. Native -O0 and -O1
        for opt_label, opt_flags in [("native-O0", []), ("native-O1", ["-O1"])]:
            exe = os.path.join(tmp_dir, f"parity_{variant}_{opt_label}.exe")
            rb = run_cmd([compiler, "build", "--std-root", std_root] + opt_flags + [src_path, "-o", exe], root)
            if rb.returncode != 0:
                print(f"FAIL {variant} build {opt_label}: rc={rb.returncode} err={rb.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
                return 1
            rr = run_cmd([exe], root)
            if rr.returncode != 42:
                print(f"FAIL {variant} run {opt_label}: rc={rr.returncode}", file=sys.stderr)
                return 1
            outputs[opt_label] = rr.stdout.decode("utf-8", errors="replace").strip()

        # 5. Assert bit-identical outputs across all clones & modes (ASIMD-74)
        ref = outputs["interp:sse2"]
        if not ref:
            print(f"FAIL {variant}: empty output", file=sys.stderr)
            return 1
        for k, v in outputs.items():
            if v != ref:
                print(f"FAIL {variant}: mismatch {k}={v!r} vs interp:sse2={ref!r}", file=sys.stderr)
                return 1

    print("T478-MV-PARITY-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
