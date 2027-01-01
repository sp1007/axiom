#!/usr/bin/env python3
"""E16.2: Axiom .so — @export visible, internal hidden, SONAME, called from
Axiom PIE, std.sys.linux_dl dlopen/dlsym, and a gcc C host."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Suite, parse_elf, GREET, MAIN, DT_SONAME, linux_tool

DLOPEN_MAIN = """
use std.sys.linux_dl.DynLib;

@intrinsic fn address_of<T>(val: T) -> *const T { 0 as *const T }
@intrinsic fn address_of_mut<T>(val: mut_view<T>) -> *mut T { 0 as *mut T }

fn cstr(s: Str) -> *const u8 {
    unsafe { *(address_of(s) as *const *const u8) }
}

pub fn main() -> i32 {
    let lib: DynLib = DynLib.open(cstr("./libgreet.so"));
    if !lib.is_open() {
        return 1i32;
    }
    let addr: usize = lib.sym_addr(cstr("greet_add"));
    if addr == 0 {
        return 2i32;
    }
    let mut slot: usize = addr;
    let f: extern "C" fn(i64, i64) -> i64 = unsafe { *(address_of_mut(slot) as *mut extern "C" fn(i64, i64) -> i64) };
    if unsafe { f(40i64, 2i64) } != 42i64 {
        return 3i32;
    }
    if lib.sym_addr(cstr("greet_hidden_helper")) != 0 {
        print("hidden-resolvable");
    }
    print("dlopen-ok");
    0i32
}
"""

C_HOST = """
#include <stdio.h>
long greet_add(long, long);
long greet_mul(long, long);
int main(void) {
    if (greet_add(40, 2) != 42) return 1;
    if (greet_mul(6, 7) != 42) return 2;
    puts("c-host-ok");
    return 0;
}
"""


def main():
    s = Suite(sys.argv, "shared_object")
    so = s.build("greet.ax", GREET, "libgreet.so", ["--kind", "dll"])
    elf = parse_elf(so)
    s.check(elf["e_type"] == 3, ".so e_type != ET_DYN")
    s.check(DT_SONAME in elf["dynamic"],
            "DT_SONAME absent in Axiom .so (AXS-ELFD-004)")
    dyn = s.readelf(so, ["-d", "-W"])
    s.check("Library soname: [libgreet.so]" in dyn,
            "DT_SONAME != libgreet.so (AXS-ELFD-004):\n" + dyn)
    syms = s.readelf(so, ["--dyn-syms", "-W"])
    s.check("greet_add" in syms and "greet_mul" in syms, "exports missing from .dynsym")
    for line in syms.splitlines():
        if "greet_hidden_helper" in line and "HIDDEN" not in line:
            s.check(False, "internal symbol exported STV_DEFAULT, not STV_HIDDEN: " + line.strip())
    # (a) Axiom PIE
    exe = s.build("main.ax", MAIN, "prog", ["--pie", "-L", s.tmp, "-lgreet", "-lc"])
    r = s.run_prog(exe)
    s.check(r.returncode == 0 and r.stdout == b"from-printfrom-puts\n", "PIE->.so rc=%d out=%r" % (r.returncode, r.stdout))
    # (b) dlopen via std.sys.linux_dl
    dl = s.build("dlmain.ax", DLOPEN_MAIN, "dlprog", ["--pie", "-lc"])
    r = s.run_prog(dl)
    s.check(b"hidden-resolvable" not in r.stdout,
            "dlopen resolves internal symbol greet_hidden_helper")
    s.check(r.returncode == 0 and b"dlopen-ok" in r.stdout,
            "dlopen rc=%d out=%r err=%r" % (r.returncode, r.stdout, r.stderr[-500:]))
    # (c) gcc C host
    if linux_tool("gcc"):
        host_src = s.write("host.c", C_HOST)
        host = os.path.join(s.tmp, "chost")
        r = s.run(["gcc", "-o", host, host_src, "-L", s.tmp, "-lgreet",
                   "-Wl,-rpath," + s.tmp])
        s.builds += 1
        s.check(r.returncode == 0, "gcc host link: %s" % r.stderr.decode()[-1000:])
        r = s.run_prog(host)
        s.check(r.returncode == 0 and b"c-host-ok" in r.stdout,
                "C host rc=%d out=%r" % (r.returncode, r.stdout))
    else:
        s.skip_leg("gcc C host (gcc absent)")
    s.done()


if __name__ == "__main__":
    main()
