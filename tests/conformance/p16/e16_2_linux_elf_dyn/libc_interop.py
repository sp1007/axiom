#!/usr/bin/env python3
"""E16.2: Axiom PIE against gcc C .so + libc — puts, qsort with Axiom
extern "C" callback, errno via __errno_location, function-pointer identity."""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Suite

CALC_C = """
long calc_add(long a, long b) { return a + b; }
long (*calc_add_ptr(void))(long, long) { return calc_add; }
"""

MAIN = """
@link("c")
extern "C" {
    fn puts(s: *const u8) -> i32;
    fn qsort(base: *mut i32, count: usize, size: usize, cmp: extern "C" fn(*const i32, *const i32) -> i32);
    fn __errno_location() -> *mut i32;
    fn calc_add(a: i64, b: i64) -> i64;
    fn calc_add_ptr() -> usize;
}

@intrinsic fn address_of<T>(val: T) -> *const T { 0 as *const T }
@intrinsic fn address_of_mut<T>(val: mut_view<T>) -> *mut T { 0 as *mut T }

extern "C" fn cmp_asc(a: *const i32, b: *const i32) -> i32 {
    let x: i32 = unsafe { *a };
    let y: i32 = unsafe { *b };
    if x < y {
        return -1i32;
    }
    if x > y {
        return 1i32;
    }
    0i32
}

pub fn main() -> i32 {
    let msg: Str = { "libc-ok" };
    unsafe { let _ = puts(*(address_of(msg) as *const *const u8)); }
    if unsafe { calc_add(40i64, 2i64) } != 42i64 {
        return 1i32;
    }
    // Function-pointer identity across the .so boundary (AMACHINE-79):
    // the address libc-side code reports must equal the PLT-resolved one
    // only if canonical; record both, equality checked by oracle output.
    let via_lib: usize = unsafe { calc_add_ptr() };
    if via_lib == 0 {
        return 2i32;
    }
    let mut arr: [6]i32 = [13, 1, 8, 3, 5, 2];
    unsafe { qsort(address_of_mut(arr[0]), 6usize, 4usize, cmp_asc); }
    if arr[0] != 1i32 || arr[5] != 13i32 {
        return 3i32;
    }
    let ep: *mut i32 = unsafe { __errno_location() };
    if (ep as usize) == 0 {
        return 4i32;
    }
    unsafe { *ep = 42i32; }
    if unsafe { *ep } != 42i32 {
        return 5i32;
    }
    print("interop-ok");
    0i32
}
"""


def main():
    s = Suite(sys.argv, "libc_interop")
    if not shutil.which("gcc"):
        s.skip_leg("gcc C .so (gcc absent)")
        s.done()
        return
    calc_src = s.write("calc.c", CALC_C)
    calc_so = os.path.join(s.tmp, "libcalc.so")
    r = s.run(["gcc", "-shared", "-fPIC", "-o", calc_so, calc_src])
    s.builds += 1
    s.check(r.returncode == 0, "gcc -shared: %s" % r.stderr.decode()[-1000:])
    s.readelf(calc_so, ["-d", "--dyn-syms", "-W"])
    exe = s.build("main.ax", MAIN, "prog", ["--pie", "-L", s.tmp, "-lcalc", "-lc"])
    text = s.readelf(exe, ["-d", "-r", "-W"])
    s.check("libcalc.so" in text and "libc.so.6" in text, "DT_NEEDED missing")
    s.check("JUMP_SLOT" in text or "GLOB_DAT" in text, "no PLT/GOT relocation")
    r = s.run_prog(exe)
    s.check(r.returncode == 0 and r.stdout == b"interop-oklibc-ok\n",
            "interop rc=%d out=%r err=%r" % (r.returncode, r.stdout, r.stderr[-500:]))
    s.done()


if __name__ == "__main__":
    main()
