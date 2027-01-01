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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "conformance", "p16", "e16_2_linux_elf_dyn"))
from common import linux_cmd, linux_tool, libc_dir_args  # noqa: E402

sys.stdout.reconfigure(newline="\n")

GREET = """
@export
extern "C" fn greet_add(a: i64, b: i64) -> i64 {
    a + b
}

@export
extern "C" fn greet_mul(a: i64, b: i64) -> i64 {
    a * b
}

pub fn greet_not_exported(a: i64) -> i64 {
    a + 100i64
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
    let msg: Str = { "from-puts" };
    unsafe { let _ = puts(*(address_of(msg) as *const *const u8)); }
    print("from-print");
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
    if cmd[0] != sys.argv[1]:
        cmd = linux_cmd(cmd, os.getcwd(), {"LD_LIBRARY_PATH": env["LD_LIBRARY_PATH"]} if env else None)
    elif "-lc" in cmd:
        cmd = cmd + libc_dir_args(os.path.dirname(cmd[cmd.index("-o") + 1]))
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
    for path, want in ((so, ["DYN", "greet_add", "greet_mul"]), (exe, ["DYN", "libc.so.6", "libgreet.so", "puts"])):
        r = run(["readelf", "-d", "--dyn-syms", "-h", path])
        if "readelf: Error" in (r.stdout + r.stderr) or r.returncode != 0:
            fail("readelf %s" % path, r)
        for w in want:
            if w not in r.stdout:
                fail("readelf %s missing %s" % (path, w), r)
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = tmp
    r = run([exe], env=env)
    if r.returncode != 0 or r.stdout != "from-printfrom-puts\n":
        fail("run PIE rc=%s stdout=%r" % (r.returncode, r.stdout), r)
    # Lazy binding regression (T659 QA round 2): .got.plt must not share
    # the RELRO page, or the resolver segfaults on first call.
    lazy = os.path.join(tmp, "prog_lazy")
    r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
             "--lazy-plt", "--std-root", os.path.join(root, "std"),
             "-L", tmp, "-lgreet", "-lc", "-o", lazy, main_src])
    if r.returncode != 0:
        fail("build lazy PIE", r)
    r = run([lazy], env=env)
    if r.returncode != 0 or r.stdout != "from-printfrom-puts\n":
        fail("run lazy PIE rc=%s stdout=%r" % (r.returncode, r.stdout), r)

    # Non-exported function must not be in .dynsym (T659a point 5).
    r = run(["readelf", "--dyn-syms", "-W", so])
    if "readelf: Error" in (r.stdout + r.stderr) or r.returncode != 0:
        fail("readelf dyn-syms", r)
    if "greet_not_exported" in r.stdout:
        fail("non-exported greet_not_exported in .dynsym", r)
    # Typo'd import is a build error naming the symbol (point 2).
    typo_src = os.path.join(tmp, "typo.ax")
    with open(typo_src, "w") as f:
        f.write(MAIN.replace("greet_add", "greet_ad"))
    r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
             "--std-root", os.path.join(root, "std"),
             "-L", tmp, "-lgreet", "-lc", "-o", os.path.join(tmp, "typo"), typo_src])
    if r.returncode == 0 or "greet_ad" not in (r.stdout + r.stderr):
        fail("typo greet_ad not reported at build", r)
    # Missing library is a build error (point 3).
    r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
             "--std-root", os.path.join(root, "std"),
             "-L", tmp, "-lnosuchxyz", "-lc", "-o", os.path.join(tmp, "nolib"), main_src])
    if r.returncode == 0 or "nosuchxyz" not in (r.stdout + r.stderr):
        fail("-lnosuchxyz not reported at build", r)
    # Archive only: -lst with only libst.a links it statically (point 3).
    if linux_tool("gcc") and linux_tool("ar"):
        st_c = os.path.join(tmp, "st.c")
        with open(st_c, "w") as f:
            f.write("long st_add(long a, long b) { return a + b; }\n")
        st_o = os.path.join(tmp, "st.o")
        r = run(["gcc", "-c", "-o", st_o, st_c])
        if r.returncode != 0:
            fail("gcc st.c", r)
        r = run(["ar", "rcs", os.path.join(tmp, "libst.a"), st_o])
        if r.returncode != 0:
            fail("ar libst.a", r)
        st_main = os.path.join(tmp, "stmain.ax")
        with open(st_main, "w") as f:
            f.write("""
@link("c")
extern "C" {
    fn st_add(a: i64, b: i64) -> i64;
}
pub fn main() -> i32 {
    if unsafe { st_add(40i64, 2i64) } != 42i64 {
        return 1i32;
    }
    print("archive-ok");
    0i32
}
""")
        st_exe = os.path.join(tmp, "stprog")
        r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
                 "--std-root", os.path.join(root, "std"),
                 "-L", tmp, "-lst", "-lc", "-o", st_exe, st_main])
        if r.returncode != 0:
            fail("build archive-only PIE", r)
        r = run(["readelf", "-d", "-W", st_exe])
        if "readelf: Error" in (r.stdout + r.stderr) or "libst.so" in r.stdout:
            fail("archive-only PIE has DT_NEEDED libst.so", r)
        r = run([st_exe], env=env)
        if r.returncode != 0 or r.stdout != "archive-ok":
            fail("run archive-only PIE rc=%s stdout=%r" % (r.returncode, r.stdout), r)
        # Data symbol through a C object: relative reference must go
        # through the GOT, not the PLT entry (point 4).
        data_c = os.path.join(tmp, "data.c")
        with open(data_c, "w") as f:
            f.write("long greet_value = 42;\n"
                    "extern char **environ;\n"
                    "long read_environ0(void) { return environ[0] != 0; }\n")
        data_so = os.path.join(tmp, "libdata.so")
        r = run(["gcc", "-shared", "-fPIC", "-o", data_so, data_c])
        if r.returncode != 0:
            fail("gcc libdata.so", r)
        reader_c = os.path.join(tmp, "reader.c")
        with open(reader_c, "w") as f:
            f.write("extern long greet_value;\n"
                    "long read_value(void) { return greet_value; }\n")
        reader_o = os.path.join(tmp, "reader.o")
        # No -fPIC: PC32 relative reference to the imported data symbol.
        r = run(["gcc", "-c", "-fno-pic", "-o", reader_o, reader_c])
        if r.returncode != 0:
            fail("gcc reader.c", r)
        data_main = os.path.join(tmp, "datamain.ax")
        with open(data_main, "w") as f:
            f.write("""
@link("c")
extern "C" {
    fn read_value() -> i64;
}
pub fn main() -> i32 {
    if unsafe { read_value() } != 42i64 {
        return 1i32;
    }
    print("data-ok");
    0i32
}
""")
        data_exe = os.path.join(tmp, "dataprog")
        r = run([compiler, "build", "--target", "x86_64-linux", "--pie",
                 "--std-root", os.path.join(root, "std"),
                 "-L", tmp, "-ldata", "-lc", "-o", data_exe, data_main, reader_o])
        if r.returncode != 0:
            fail("build data-symbol PIE", r)
        r = run([data_exe], env=env)
        if r.returncode != 0 or r.stdout != "data-ok":
            fail("run data-symbol PIE rc=%s stdout=%r" % (r.returncode, r.stdout), r)
    print("LINUX-DYN-OK")


if __name__ == "__main__":
    main()
