#!/usr/bin/env python3
"""Verify -O2 is distinct from -O1 and semantically identical to --interp, -O0, and -O1."""
import hashlib
import os
import subprocess
import sys

NORMAL_SRC = r"""
struct Pair { a: i64, b: i64 }

struct Guard { id: i32 }
impl Drop for Guard {
    fn drop(self: mut_view<Guard>) {
        print("D")
        print_int(self.id as i64)
        print(" ")
    }
}

fn work(n: usize) -> i64 {
    let g1 = Guard { id: 1 }
    let g2 = Guard { id: 2 }
    let mut arr: [64]i64 = [0i64; 64]
    let mut i: usize = 0
    while i < 64 {
        let p = Pair { a: (i as i64) * 3i64 + 1i64, b: (i as i64) % 7i64 }
        arr[i] = p.a + p.b + ((i as i64) / 5i64)
        i = i + 1
    }
    let mut s: i64 = 0
    let mut k: usize = 0
    while k < n {
        let idx = k % 64
        let v = arr[idx]
        let t1 = (k as i64) * 2i64 + 1i64
        let t2 = (k as i64) * 2i64 + 1i64
        s = s + v + (t1 - t2)
        k = k + 1
    }
    let _ = g1.id + g2.id
    s
}

fn main() -> i32 {
    let r = work(128)
    print_int(r)
    print("\n")
    0
}
"""

TRAP_DIV0_SRC = r"""
fn divide(a: u64, b: u64) -> u64 { a / b }
fn main() -> i32 {
    print("pre-div0\n")
    let x = divide(100u64, 0u64)
    print_int(x as i64)
    0
}
"""

TRAP_BOUNDS_SRC = r"""
fn read_at(i: usize) -> i64 {
    let a = [10i64, 20i64, 30i64]
    a[i]
}
fn main() -> i32 {
    print_int(read_at(2))
    print("\n")
    print_int(read_at(3))
    print("\n")
    0
}
"""


def run(cmd, timeout=120):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=timeout)
    return p.returncode, p.stdout


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check_program(compiler, std_root, tmp, name, src, expect_exit):
    src_path = os.path.join(tmp, f"{name}.ax")
    with open(src_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(src)
    std = ["--std-root", std_root]
    rc_i, out_i = run([compiler, "run", src_path] + std)
    if rc_i != expect_exit:
        sys.exit(f"{name}: interp exit {rc_i} != expected {expect_exit}")
    hashes = {}
    sizes = {}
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
        hashes[opt] = sha256(exe)
        sizes[opt] = os.path.getsize(exe)
    return hashes, sizes


def main():
    compiler = sys.argv[1]
    tmp = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")

    h_norm, s_norm = check_program(compiler, std_root, tmp, "normal", NORMAL_SRC, 0)
    if h_norm["-O1"] == h_norm["-O2"]:
        sys.exit(f"FAIL: -O2 binary is byte-identical to -O1 (size={s_norm['-O1']})")

    check_program(compiler, std_root, tmp, "trap_div0", TRAP_DIV0_SRC, 101)
    check_program(compiler, std_root, tmp, "trap_bounds", TRAP_BOUNDS_SRC, 101)

    print(
        f"o2_distinct_and_equiv: OK (O1={s_norm['-O1']}B sha={h_norm['-O1'][:10]}, "
        f"O2={s_norm['-O2']}B sha={h_norm['-O2'][:10]})"
    )


if __name__ == "__main__":
    main()
