import subprocess
import sys

def main():
    compiler, std_root, test_dir = sys.argv[1], sys.argv[2], sys.argv[3]

    # 1. Baseline SSE2 file: must have ZERO .v256 instructions, 2x vadd.v128.f32x4 for split_v256_on_sse2,
    #    and 4x vadd.v128.i32x4 for split_v512_on_sse2 (plus 1 in vec128_int_ops = >= 5 total).
    p1 = subprocess.run(
        [compiler, "inspect", "--emit=lir", "--std-root", std_root, f"{test_dir}/vec_ops_baseline.ax"],
        capture_output=True, text=True, check=True,
    )
    out1 = p1.stdout
    if ".v256" in out1:
        print("FAIL: found .v256 in baseline SSE2 LIR dump")
        return 1
    f32x4_adds = out1.count("= vadd.v128.f32x4 v")
    if f32x4_adds < 3:
        print(f"FAIL: expected >=3 vadd.v128.f32x4 (1 in vec128_ops + 2 from v256 split), got {f32x4_adds}")
        return 1
    i32x4_adds = out1.count("= vadd.v128.i32x4 v")
    if i32x4_adds < 5:
        print(f"FAIL: expected >=5 vadd.v128.i32x4 (1 in vec128_int_ops + 4 from v512 split), got {i32x4_adds}")
        return 1

    # 2. AVX2 file: preserves native v256 in @target_feature("avx2") fns, splits v512 -> 2x v256,
    #    and still splits non-avx2 f32x8 -> 2x v128.
    p2 = subprocess.run(
        [compiler, "inspect", "--emit=lir", "--std-root", std_root, f"{test_dir}/vec_avx2_preserve.ax"],
        capture_output=True, text=True, check=True,
    )
    out2 = p2.stdout
    if out2.count("= vadd.v256.f32x8 v") != 1:
        print("FAIL: expected exactly 1 vadd.v256.f32x8 in avx2_f32x8_add")
        return 1
    if out2.count("= vadd.v256.i32x8 v") < 3:
        # 2 from split of i32x16 -> 2x v256 + 1 from pairwise reduction fold
        print("FAIL: expected >=3 vadd.v256.i32x8 in avx2_i32x16_split_to_2x_v256")
        return 1
    if out2.count("= vadd.v128.f32x4 v") != 2:
        print("FAIL: expected exactly 2 vadd.v128.f32x4 in baseline_f32x8_splits_to_v128")
        return 1

    print("LIR-SIMD-SPLIT-VERIFY PASS")
    return 0

if __name__ == "__main__":
    sys.exit(main())
