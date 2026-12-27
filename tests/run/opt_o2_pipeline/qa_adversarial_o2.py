#!/usr/bin/env python3
"""T799r QA adversarial differential test across --interp, -O0, -O1, -O2."""
import os
import subprocess
import sys

NORMAL_SRC = r"""
fn ret_bool(x: i64) -> bool {
    (x & 1i64) != 0i64
}

fn bool_cross_block_and_calls(n: i64) -> i64 {
    let mut flag = false;
    let mut acc: i64 = 0;
    let mut i: i64 = 0;
    while i < n {
        if ret_bool(i) {
            flag = !flag;
        }
        let c1 = !ret_bool(i);
        let c2 = !c1;
        let c3 = !c2;
        if flag && c3 {
            acc = acc + i * 3i64;
        } else if !flag && c2 {
            acc = acc + i;
        }
        i = i + 1i64;
    }
    acc
}

fn mul_div_clobber_pressure(a: u64, b: u64, c: u64, d: u64, e: u64, f: u64) -> u64 {
    // Keep many values live across 64-bit unsigned mul (overflow check) and div/rem
    // to catch any RAX/RDX clobber mask mismatch.
    let p1 = a * b;
    let q1 = c / d;
    let r1 = c % d;
    let p2 = (e + 1u64) * (f + 1u64);
    let q2 = (p1 / 2u64 + p2) / (d + 1u64);
    let r2 = (p1 / 2u64 + p2) % (d + 1u64);
    (a ^ b ^ c ^ d ^ e ^ f) ^ (p1 ^ q1 ^ r1 ^ p2 ^ q2 ^ r2)
}

fn lt_guard_mutate_safe(mut x: i64, n: i64) -> i64 {
    let mut out: i64 = 0;
    if x < n {
        x = n + 5i64;
        if x < n {
            out = 999i64;
        } else {
            out = x;
        }
    }
    out
}

fn main() -> i32 {
    print_int(bool_cross_block_and_calls(25i64));
    print(" ");
    let v = mul_div_clobber_pressure(4294967295u64, 4294967295u64, 18446744073709551615u64, 4294967296u64, 1000u64, 2000u64);
    print_int((v % 1000000007u64) as i64);
    print(" ");
    print_int(lt_guard_mutate_safe(3i64, 10i64));
    print("\n");
    0
}
"""

TRAP_CASES = {
    "i64_min_div_neg1": r"""
fn f(a: i64) -> i64 { a / -1i64 }
fn main() -> i32 {
    let m: i64 = -9223372036854775807i64 - 1i64;
    print_int(f(m));
    0
}
""",
    "i8_min_rem_neg1": r"""
fn f(a: i8) -> i8 { a % -1i8 }
fn main() -> i32 {
    let m: i8 = -128i8;
    print_int(f(m) as i64);
    0
}
""",
    "u64_rem_zero": r"""
fn f(a: u64, b: u64) -> u64 { a % b }
fn main() -> i32 {
    print_int(f(123u64, 0u64) as i64);
    0
}
""",
    "u64_mul_2p63_x2": r"""
fn f(a: u64, b: u64) -> u64 { a * b }
fn main() -> i32 {
    print_int(f(9223372036854775808u64, 2u64) as i64);
    0
}
""",
    "lt_guard_mutated_ovf": r"""
fn f(mut x: i64, n: i64) -> i64 {
    if x < n {
        x = 9223372036854775807i64;
        return x + 1i64;
    }
    0i64
}
fn main() -> i32 {
    print_int(f(0i64, 10i64));
    0
}
""",
    "lt_guard_escaped_ovf": r"""
fn bump(p: mut_view<i64>) { *p = 9223372036854775807i64; }
fn f(mut x: i64, n: i64) -> i64 {
    if x < n {
        bump(mut_view(x));
        return x + 1i64;
    }
    0i64
}
fn main() -> i32 {
    print_int(f(0i64, 10i64));
    0
}
""",
}


def run(cmd, timeout=120):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=timeout)
    return p.returncode, p.stdout


def check_case(compiler, std_root, tmp, name, src, expect_exit):
    src_path = os.path.join(tmp, f"{name}.ax")
    with open(src_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(src)
    std = ["--std-root", std_root]
    rc_i, out_i = run([compiler, "run", src_path] + std)
    if rc_i != expect_exit:
        sys.exit(f"{name}: interp exit {rc_i} != expected {expect_exit}")
    for opt in ("-O0", "-O1", "-O2"):
        exe = os.path.join(tmp, f"{name}{opt}.exe")
        rc_b, out_b = run([compiler, "build", src_path, "-o", exe, opt] + std, timeout=180)
        if rc_b != 0:
            sys.exit(f"{name} {opt}: build failed (rc={rc_b}): {out_b.decode('utf-8', 'replace')}")
        rc_r, out_r = run([exe], timeout=60)
        if rc_r != rc_i or out_r != out_i:
            sys.exit(
                f"{name} {opt}: mismatch vs interp: rc={rc_r} vs {rc_i}, "
                f"out={out_r!r} vs {out_i!r}"
            )
    return out_i


def main():
    compiler = sys.argv[1]
    tmp = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")

    out_n = check_case(compiler, std_root, tmp, "qa_normal", NORMAL_SRC, 0)
    for name, src in TRAP_CASES.items():
        check_case(compiler, std_root, tmp, name, src, 101)

    print(f"qa_adversarial_o2: OK (normal={out_n.decode('utf-8', 'replace').strip()}, traps={len(TRAP_CASES)})")


if __name__ == "__main__":
    main()
