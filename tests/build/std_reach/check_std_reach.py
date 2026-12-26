#!/usr/bin/env python3
"""T651o (E16.9) build test: std reachability, fn tables, private generics, --kind lib, and Linux parity."""

import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd, cwd=None):
    return subprocess.run(cmd, capture_output=True, cwd=cwd)


def fail(msg):
    sys.stderr.write("FAIL: " + msg + "\n")
    sys.exit(1)


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return "/mnt/" + s[0].lower() + s[2:]
    return s


def has_wsl() -> bool:
    if shutil.which("wsl") is None:
        return False
    r = run(["wsl", "true"])
    return r.returncode == 0


def build_and_run_win(compiler: Path, src: Path, exe: Path, expected_rc: int, expected_out: bytes = None, extra_args=None):
    cmd = [str(compiler), "build"]
    if extra_args:
        cmd.extend(extra_args)
    cmd.extend([str(src), "-o", str(exe)])
    r = run(cmd)
    if r.returncode != 0 or not exe.exists():
        fail(f"build failed ({' '.join(cmd)}): rc={r.returncode}\n{r.stderr.decode('utf-8', 'replace')}")
    rr = run([str(exe)])
    if rr.returncode != expected_rc:
        fail(f"run {exe.name} exit={rr.returncode}, expected {expected_rc}\nstdout={rr.stdout!r}\nstderr={rr.stderr!r}")
    if expected_out is not None:
        norm = rr.stdout.replace(b"\r\n", b"\n")
        if norm != expected_out:
            fail(f"run {exe.name} stdout={rr.stdout!r}, expected {expected_out!r}")


def build_and_run_linux(compiler: Path, src: Path, elf: Path, expected_rc: int, expected_out: bytes = None, extra_args=None):
    cmd = [str(compiler), "build", "--target", "x86_64-linux"]
    if extra_args:
        cmd.extend(extra_args)
    cmd.extend([str(src), "-o", str(elf)])
    r = run(cmd)
    if r.returncode != 0 or not elf.exists():
        fail(f"linux build failed ({' '.join(cmd)}): rc={r.returncode}\n{r.stderr.decode('utf-8', 'replace')}")
    welf = win_to_wsl(elf)
    run(["wsl", "chmod", "+x", welf])
    rr = run(["wsl", welf])
    if rr.returncode != expected_rc:
        fail(f"linux run {elf.name} exit={rr.returncode}, expected {expected_rc}\nstdout={rr.stdout!r}\nstderr={rr.stderr!r}")
    if expected_out is not None:
        norm = rr.stdout.replace(b"\r\n", b"\n")
        if norm != expected_out:
            fail(f"linux run {elf.name} stdout={rr.stdout!r}, expected {expected_out!r}")


def write_pkg(root: Path, name: str, files: dict) -> Path:
    src_dir = root / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    (root / "axiom.toml").write_text(f'[package]\nname = "{name}"\nversion = "0.1.0"\n', encoding="utf-8")
    for rel, content in files.items():
        (src_dir / rel).write_text(content, encoding="utf-8")
    return root


def main():
    if len(sys.argv) != 3:
        fail("usage: check_std_reach.py <compiler> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    tmp = Path(sys.argv[2]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    wsl_ok = has_wsl()

    modes = [("default", []), ("lowmem", ["--low-memory"])]

    # 1. Multi-module: std call only in module sorted BEFORE main.ax (b.ax) and AFTER main.ax (z.ax)
    for mod_name in ("b", "z"):
        pkg = write_pkg(tmp / f"pkg_mod_{mod_name}", f"pkg_mod_{mod_name}", {
            "main.ax": (
                f"use {mod_name}.check\n"
                f"fn main() -> i32 {{ if check(47u8) {{ 1 }} else {{ 0 }} }}\n"
            ),
            f"{mod_name}.ax": (
                "use std.path.is_separator\n"
                "use std.io.println\n"
                "pub fn check(c: u8) -> bool { println(\"ok\"); is_separator(c) }\n"
            ),
        })
        for mlabel, margs in modes:
            build_and_run_win(compiler, pkg, tmp / f"mod_{mod_name}_{mlabel}.exe", 1, b"ok\n", margs)
        if wsl_ok:
            build_and_run_linux(compiler, pkg, tmp / f"mod_{mod_name}_linux", 1, b"ok\n")

    # 2. Functions in [f; n], array literal, struct field, static, const, enum payload, arg, return
    single_cases = [
        ("repeat", "use std.path.is_separator\nfn main() -> i32 { let t = [is_separator; 2]; if t[0](47u8) { 1 } else { 0 } }\n", 1),
        ("array_lit", "use std.path.is_separator\nfn main() -> i32 { let t = [is_separator, is_separator]; if t[1](47u8) { 2 } else { 0 } }\n", 2),
        ("static_tbl", "use std.path.is_separator\nstatic T: [2]fn(u8) -> bool = [is_separator, is_separator];\nfn main() -> i32 { if T[1](47u8) { 3 } else { 0 } }\n", 3),
        ("const_tbl", "use std.path.is_separator\nconst T: [2]fn(u8) -> bool = [is_separator, is_separator];\nfn main() -> i32 { if T[0](47u8) { 4 } else { 0 } }\n", 4),
        ("struct_fld", "use std.path.is_separator\nstruct S { f: fn(u8) -> bool }\nfn main() -> i32 { let s = S { f: is_separator }; if (s.f)(47u8) { 5 } else { 0 } }\n", 5),
        ("enum_pay", "use std.path.is_separator\nenum E { Fn(fn(u8) -> bool), None }\nfn main() -> i32 { let e = E.Fn(is_separator); match e { E.Fn(f) => if f(47u8) { 6 } else { 0 }, E.None => 0 } }\n", 6),
        ("as_arg", "use std.path.is_separator\nfn call_it(f: fn(u8) -> bool, c: u8) -> i32 { if f(c) { 7 } else { 0 } }\nfn main() -> i32 { call_it(is_separator, 47u8) }\n", 7),
        ("returned", "use std.path.is_separator\nfn get_fn() -> fn(u8) -> bool { is_separator }\nfn main() -> i32 { let f = get_fn(); if f(47u8) { 8 } else { 0 } }\n", 8),
    ]
    for cname, src_text, exp_rc in single_cases:
        src = tmp / f"{cname}.ax"
        src.write_text(src_text, encoding="utf-8")
        for mlabel, margs in modes:
            build_and_run_win(compiler, src, tmp / f"{cname}_{mlabel}.exe", exp_rc, extra_args=margs)
        if wsl_ok:
            build_and_run_linux(compiler, src, tmp / f"{cname}_linux", exp_rc)

    # 3. Two modules with private fn h<T>(x: T), different return types (package build)
    pkg_g_diff = write_pkg(tmp / "pkg_g_diff", "pkg_g_diff", {
        "a.ax": "fn h<T>(x: T) -> T { x }\npub fn fa() -> i64 { h<i64>(7i64) }\n",
        "b.ax": "fn h<T>(x: T) -> i32 { 3 }\npub fn fb() -> i32 { h<i64>(7i64) }\n",
        "main.ax": "use a.fa\nuse b.fb\nfn main() -> i32 { (fa() as i32) + fb() }\n",
    })
    for mlabel, margs in modes:
        build_and_run_win(compiler, pkg_g_diff, tmp / f"g_diff_{mlabel}.exe", 10, extra_args=margs)
    if wsl_ok:
        build_and_run_linux(compiler, pkg_g_diff, tmp / "g_diff_linux", 10)

    # 4. Separate --kind obj compilation of two modules with private fn h<T>(x: T) (different return types)
    sep_diff = tmp / "sep_diff"
    (sep_diff / "a").mkdir(parents=True, exist_ok=True)
    (sep_diff / "b").mkdir(parents=True, exist_ok=True)
    (sep_diff / "a" / "a.ax").write_text("fn h<T>(x: T) -> T { x }\npub fn fa() -> i64 { h<i64>(7i64) }\n", encoding="utf-8")
    (sep_diff / "b" / "b.ax").write_text("fn h<T>(x: T) -> i32 { 3 }\npub fn fb() -> i32 { h<i64>(7i64) }\n", encoding="utf-8")
    (sep_diff / "main.ax").write_text('extern "C" { fn fa() -> i64; fn fb() -> i32; }\nfn main() -> i32 { unsafe { (fa() as i32) + fb() } }\n', encoding="utf-8")
    r_a = run([str(compiler), "build", "--kind", "obj", str(sep_diff / "a" / "a.ax"), "-o", str(sep_diff / "a.obj")])
    r_b = run([str(compiler), "build", "--kind", "obj", str(sep_diff / "b" / "b.ax"), "-o", str(sep_diff / "b.obj")])
    if r_a.returncode != 0 or r_b.returncode != 0:
        fail(f"sep_diff obj build failed: a={r_a.returncode} b={r_b.returncode}\n{r_a.stderr.decode('utf-8','replace')}\n{r_b.stderr.decode('utf-8','replace')}")
    build_and_run_win(compiler, sep_diff / "main.ax", sep_diff / "out.exe", 10, extra_args=[str(sep_diff / "a.obj"), str(sep_diff / "b.obj")])

    # 5. Separate --kind obj with private fn h<T>(x: T) -> i32 (equal signature, different bodies)
    sep_eq = tmp / "sep_eq"
    (sep_eq / "a").mkdir(parents=True, exist_ok=True)
    (sep_eq / "b").mkdir(parents=True, exist_ok=True)
    (sep_eq / "a" / "a.ax").write_text("fn h<T>(x: T) -> i32 { 11 }\npub fn fa() -> i32 { h<i64>(0i64) }\n", encoding="utf-8")
    (sep_eq / "b" / "b.ax").write_text("fn h<T>(x: T) -> i32 { 31 }\npub fn fb() -> i32 { h<i64>(0i64) }\n", encoding="utf-8")
    (sep_eq / "main.ax").write_text('extern "C" { fn fa() -> i32; fn fb() -> i32; }\nfn main() -> i32 { unsafe { fa() + fb() } }\n', encoding="utf-8")
    r_a2 = run([str(compiler), "build", "--kind", "obj", str(sep_eq / "a" / "a.ax"), "-o", str(sep_eq / "a.obj")])
    r_b2 = run([str(compiler), "build", "--kind", "obj", str(sep_eq / "b" / "b.ax"), "-o", str(sep_eq / "b.obj")])
    if r_a2.returncode != 0 or r_b2.returncode != 0:
        fail(f"sep_eq obj build failed: a={r_a2.returncode} b={r_b2.returncode}")
    build_and_run_win(compiler, sep_eq / "main.ax", sep_eq / "out.exe", 42, extra_args=[str(sep_eq / "a.obj"), str(sep_eq / "b.obj")])

    # 6. --kind lib containing a generic function and std function, linked into an exe that runs
    lib_dir = tmp / "lib_generic"
    lib_dir.mkdir(parents=True, exist_ok=True)
    (lib_dir / "lib.ax").write_text(
        "use std.io.println\n"
        "use std.path.is_separator\n"
        "fn id<T>(x: T) -> T { x }\n"
        "pub fn f() -> i32 { println(\"lib\"); if is_separator(47u8) { id<i32>(42) } else { 0 } }\n",
        encoding="utf-8",
    )
    (lib_dir / "main.ax").write_text(
        'extern "C" { fn f() -> i32; }\n'
        'fn main() -> i32 { unsafe { f() } }\n',
        encoding="utf-8",
    )
    lib_path = lib_dir / "mylib.lib"
    r_lib = run([str(compiler), "build", "--kind", "lib", str(lib_dir / "lib.ax"), "-o", str(lib_path)])
    if r_lib.returncode != 0 or not lib_path.exists():
        fail(f"--kind lib build failed ({r_lib.returncode}): {r_lib.stderr.decode('utf-8', 'replace')}")
    build_and_run_win(compiler, lib_dir / "main.ax", lib_dir / "out.exe", 42, b"lib\n", extra_args=[str(lib_path)])

    print("std_reach checks passed" + (" (with WSL)" if wsl_ok else " (no WSL)"))


if __name__ == "__main__":
    main()
