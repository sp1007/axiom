#!/usr/bin/env python3
"""T659 oracle: PIE + shared object linking libc and a custom .so (SPEC-82).

Builds libgreet.so with axiomc --kind dll, a PIE importing puts (libc) and
greet_add (custom .so) via -L/-l, runs it with LD_LIBRARY_PATH, and checks
readelf output. Any "readelf: Error" is a failure (reviewer note, T659).
"""
import os
import subprocess
import sys
import tempfile

GREET = """
@export
extern "C" fn greet_add(a: i64, b: i64) -> i64 {
    a + b
}

@export
extern "C" fn greet_mul(a: i64, b: i64) -> i64 {
    a * b
}
"""

MAIN = """
@link("c")
extern "C" {
    fn puts(s: *const u8) -> i32;
    fn greet_add(a: i64, b: i64) -> i64;
    fn greet_mul(a: i64, b: i64) -> i64;
}

@intrinsic fn address_of<T>(val: T) -> *const T { 0 as *const T }

pub fn main() -> i32 {
    let msg: Str = { "hello" };
    unsafe { let _ = puts(*(address_of(msg) as *const *const u8)); }
    print("hello");
    let v: i64 = unsafe { greet_add(40i64, 2i64) };
    if v != 42i64 {
        return 1i32;
    }
    let w: i64 = unsafe { greet_mul(6i64, 7i64) };
    if w != 42i64 {
        return 2i32;
    }
    0i32
}
"""


def run(cmd, env=None):
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return r


def fail(msg, r=None):
    print("FAIL:", msg)
    if r is not None:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
    sys.exit(1)


def main():
    compiler = sys.argv[1]
    root = sys.argv[4] if len(sys.argv) > 4 else os.getcwd()
    tmp = tempfile.mkdtemp(prefix="linux_dyn_")
    greet_src = os.path.join(tmp, "greet.ax")
    main_src = os.path.join(tmp, "main.ax")
    with open(greet_src, "w") as f:
        f.write(GREET)
    with open(main_src, "w") as f:
        f.write(MAIN)
    so = os.path.join(tmp, "libgreet.so")
    r = run([compiler, "build", "--target", "x86_64-linux", "--kind", "dll",
             "--std-root", os.path.join(root, "std"), "-o", so, greet_src])
    if r.returncode != 0:
        fail("build libgreet.so", r)
    exe = os.path.join(tmp, "prog")
    r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
             "--std-root", os.path.join(root, "std"),
             "-L", tmp, "-lgreet", "-lc", "-o", exe, main_src])
    if r.returncode != 0:
        fail("build PIE", r)
    for path, want in ((so, ["DYN", "greet_add"]), (exe, ["DYN", "libc.so.6", "libgreet.so", "puts"])):
        r = run(["readelf", "-d", "--dyn-syms", "-h", path])
        if "readelf: Error" in (r.stdout + r.stderr) or r.returncode != 0:
            fail("readelf %s" % path, r)
        for w in want:
            if w not in r.stdout:
                fail("readelf %s missing %s" % (path, w), r)
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = tmp
    r = run([exe], env=env)
    if r.returncode != 0 or "hello" not in r.stdout:
        fail("run PIE rc=%s" % r.returncode, r)
    # Lazy binding regression (T659 QA round 2): .got.plt must not share
    # the RELRO page, or the resolver segfaults on first call.
    lazy = os.path.join(tmp, "prog_lazy")
    r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
             "--lazy-plt", "--std-root", os.path.join(root, "std"),
             "-L", tmp, "-lgreet", "-lc", "-o", lazy, main_src])
    if r.returncode != 0:
        fail("build lazy PIE", r)
    r = run([lazy], env=env)
    if r.returncode != 0 or "hello" not in r.stdout:
        fail("run lazy PIE rc=%s" % r.returncode, r)
    print("LINUX-DYN-OK")


if __name__ == "__main__":
    main()
