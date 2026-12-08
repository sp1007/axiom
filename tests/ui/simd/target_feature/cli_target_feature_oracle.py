#!/usr/bin/env python3
"""T476 (SPEC-44 AXS-CPU-003, AXS-CPU-010..012): `--target-feature` CLI contract and end-to-end build.

1. Unknown CLI feature tokens and disabling a mandatory baseline feature exit 2 with AX_TARGET_UNKNOWN_FEATURE.
2. `--target-feature=+avx2` and the `--target-features=` spelling make a plain caller of an `avx2` function legal;
   without it, or after `+avx2,-avx`, the same call is AX_TARGET_FEATURE_MISMATCH (exit 1).
3. A program using `@target_feature` functions through legal paths (baseline, unsafe block, unsafe fn-pointer
   coercion, feature-detected branch) builds natively and its observable exit code matches the oracle (interp).
"""

import pathlib
import subprocess
import sys


def run_cmd(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")


def assert_true(cond, msg):
    if not cond:
        raise AssertionError(msg)


CALLER_SRC = """@target_feature("avx2")
fn k_avx2(x: i32) -> i32 {
    x + 1
}

fn main() -> i32 {
    k_avx2(41)
}
"""

RUN_SRC = """fn is_x86_feature_detected(feat: Str) -> bool {
    let _ = feat
    false
}

@target_feature("sse2")
fn k_sse2(x: i32) -> i32 {
    x + 1
}

@target_feature("avx2,fma")
fn k_wide(x: i32) -> i32 {
    x * 2
}

struct Acc {
    v: i32,
}

impl Acc {
    @target_feature("popcnt")
    fn bump(self: view<Acc>, d: i32) -> i32 {
        self.v + d
    }
}

fn pick() -> fn(i32) -> i32 {
    unsafe { k_wide }
}

fn main() -> i32 {
    let a = k_sse2(1)
    let b = unsafe { k_wide(5) }
    let f = pick()
    let c = f(3)
    let acc = Acc { v: 10 }
    let d = unsafe { acc.bump(4) }
    let mut e = 0
    if is_x86_feature_detected("avx2") && is_x86_feature_detected("fma") {
        e = k_wide(100)
    }
    a + b + c + d + e
}
"""


def main():
    compiler = sys.argv[1]
    tmp_dir = pathlib.Path(sys.argv[2])
    root_dir = pathlib.Path(sys.argv[3])
    std_root = str(root_dir / "std")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    caller = tmp_dir / "tf_caller.ax"
    caller.write_text(CALLER_SRC, encoding="utf-8")

    # 1. Unknown tokens / baseline removal on the CLI are usage errors.
    for flag in ("--target-feature=+bogus", "--target-feature=avx2,nope", "--target-feature=-sse2", "--target-feature="):
        res = run_cmd([compiler, "check", "--std-root", std_root, flag, str(caller)])
        assert_true(res.returncode == 2, f"expected exit 2 for {flag}, got {res.returncode}: {res.stderr}")
        assert_true("AX_TARGET_UNKNOWN_FEATURE" in res.stderr, f"expected AX_TARGET_UNKNOWN_FEATURE for {flag}: {res.stderr}")
    res = run_cmd([compiler, "check", "--std-root", std_root, "--target-feature=+bogus", str(caller)])
    assert_true("'+bogus'" in res.stderr, f"expected the offending token in the message: {res.stderr}")

    # 2. Session features decide legality of a plain caller.
    res = run_cmd([compiler, "check", "--std-root", std_root, str(caller)])
    assert_true(res.returncode == 1, f"expected exit 1 without --target-feature, got {res.returncode}: {res.stderr}")
    assert_true("AX_TARGET_FEATURE_MISMATCH" in res.stderr, f"expected AX_TARGET_FEATURE_MISMATCH: {res.stderr}")
    for flag in ("--target-feature=+avx2", "--target-features=+avx2", "--target-feature=avx2", "--target-feature=+avx512f"):
        res = run_cmd([compiler, "check", "--std-root", std_root, flag, str(caller)])
        assert_true(res.returncode == 0, f"expected exit 0 with {flag}, got {res.returncode}: {res.stderr}")
    for flag in ("--target-feature=+avx2,-avx", "--target-feature=+avx2,-sse4.1", "--target-feature=+fma"):
        res = run_cmd([compiler, "check", "--std-root", std_root, flag, str(caller)])
        assert_true(res.returncode == 1, f"expected exit 1 with {flag}, got {res.returncode}: {res.stderr}")
        assert_true("AX_TARGET_FEATURE_MISMATCH" in res.stderr, f"expected AX_TARGET_FEATURE_MISMATCH with {flag}: {res.stderr}")

    # 3. Legal paths compile and run; native exit code equals the oracle's.
    run_src = tmp_dir / "tf_run.ax"
    run_src.write_text(RUN_SRC, encoding="utf-8")
    expected = 2 + 10 + 6 + 14 + 0
    res = run_cmd([compiler, "run", "--std-root", std_root, str(run_src)])
    assert_true(res.returncode == expected, f"interp exit {res.returncode}, expected {expected}: {res.stderr}")
    exe = tmp_dir / "tf_run.exe"
    for opt in ("-O0", "-O1"):
        res = run_cmd([compiler, "build", "--std-root", std_root, opt, "-o", str(exe), str(run_src)])
        assert_true(res.returncode == 0, f"native build {opt} failed ({res.returncode}): {res.stderr}")
        res = run_cmd([str(exe)])
        assert_true(res.returncode == expected, f"native {opt} exit {res.returncode}, expected {expected}")

    print("T476-TARGET-FEATURE-CLI-OK")


if __name__ == "__main__":
    main()
