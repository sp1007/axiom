#!/usr/bin/env python3
"""Run tests of `axiomc build --target x86_64-linux` (T651b, SPEC-80).

Usage: linux_x64.py <compiler> <root> <tmp> <group>

Builds programs for x86_64-linux with the compiler under test and runs them under Linux (in WSL when the tests run on
Windows). The expected output of a program comes from the source file's `// exit:` / `// stdout:` directives, from this
script, or (for the examples) from the Windows build of the same program.
"""

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.name == "nt"
LEVELS = ("-O0", "-O1")


def die(message):
    sys.stdout.buffer.write(("LINUX-X64 FAIL " + message + "\n").encode("utf-8", "replace"))
    sys.exit(1)


def run(cmd, **kw):
    kw.setdefault("stdout", subprocess.PIPE)
    kw.setdefault("stderr", subprocess.PIPE)
    kw.setdefault("timeout", 900)
    return subprocess.run(cmd, **kw)


class Ctx:
    def __init__(self, compiler, root, tmp):
        self.compiler = os.path.abspath(compiler)
        self.root = os.path.abspath(root)
        self.tmp = os.path.join(os.path.abspath(tmp), "linux_x64")
        os.makedirs(self.tmp, exist_ok=True)
        self.linux_dir = None
        self.builds = 0
        self.runs = 0

    def std(self):
        return "--std-root=" + os.path.join(self.root, "std")

    def build(self, inputs, name, flags=(), linux=True, cwd=None):
        out = os.path.join(self.tmp, name if linux else name + ".exe")
        if os.path.exists(out):
            os.remove(out)
        cmd = [self.compiler, "build", self.std()]
        if linux:
            cmd += ["--target", "x86_64-linux"]
        cmd += list(flags) + list(inputs) + ["-o", out]
        r = run(cmd, cwd=cwd or self.root)
        if r.returncode != 0 or not os.path.isfile(out):
            die("build %s: exit %s: %s" % (name, r.returncode, (r.stdout + r.stderr)[-3000:].decode("utf-8", "replace")))
        self.builds += 1
        return out

    # --- Linux side ---

    def sh(self, script, stdin=None, timeout=300):
        command = ["wsl.exe", "--exec", "sh", "-c", script] if WINDOWS else ["sh", "-c", script]
        return run(command, input=stdin if stdin is not None else b"", timeout=timeout)

    def linux_path(self, path):
        if not WINDOWS:
            return path
        r = run(["wsl.exe", "--exec", "wslpath", "-a", path])
        if r.returncode != 0:
            die("wslpath %s" % path)
        return r.stdout.decode("utf-8").strip()

    def workdir(self):
        if self.linux_dir is None:
            r = self.sh("mktemp -d /tmp/axiom-linux-x64.XXXXXX")
            if r.returncode != 0:
                die("mktemp in Linux failed: %r" % r.stderr)
            self.linux_dir = r.stdout.decode("utf-8").strip()
        return self.linux_dir

    def cleanup(self):
        if self.linux_dir:
            self.sh("chmod -R u+w %s; rm -rf %s" % (quote(self.linux_dir), quote(self.linux_dir)))

    def execute(self, exe, args=(), env=(), stdin=None, files=()):
        """Copies `exe` (and `files`) into an empty Linux directory and runs it there."""
        self.runs += 1
        d = "%s/run%d" % (self.workdir(), self.runs)
        script = "mkdir %s && cd %s && cp %s ./program && chmod 755 program" % (
            quote(d), quote(d), quote(self.linux_path(exe)))
        for f in files:
            script += " && cp %s ./" % quote(self.linux_path(f))
        r = self.sh(script)
        if r.returncode != 0:
            die("copy to Linux: %r" % r.stderr)
        script = "cd %s && exec env %s./program %s" % (
            quote(d), "".join(quote(e) + " " for e in env), " ".join(quote(a) for a in args))
        return self.sh(script, stdin=stdin)


def quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def unescape(text):
    out = bytearray()
    i = 0
    raw = text.encode("utf-8")
    table = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("0"): 0, ord("\\"): 92}
    while i < len(raw):
        if raw[i] == 92 and i + 1 < len(raw) and raw[i + 1] in table:
            out.append(table[raw[i + 1]])
            i += 2
        else:
            out.append(raw[i])
            i += 1
    return bytes(out)


def build_flags(path):
    """The `// flags:` directive of a reused test, without the options of the interpreter."""
    flags = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("// flags:"):
                flags = line[len("// flags:"):].split()
    if "--step-limit" in flags:
        i = flags.index("--step-limit")
        del flags[i:i + 2]
    return flags


def directives(path):
    exit_code, stdout = 0, None
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("// exit:"):
                exit_code = int(line[len("// exit:"):].strip())
            elif line.startswith("// stdout:"):
                stdout = unescape(line[len("// stdout:"):].strip())
    return exit_code, stdout


def program(ctx, name):
    """A `programs/<name>.ax.in` source copied into the temporary directory."""
    dst = os.path.join(ctx.tmp, name + ".ax")
    shutil.copyfile(os.path.join(HERE, "programs", name + ".ax.in"), dst)
    return dst


def expect(name, r, code, stdout=None, stderr_has=None):
    if r.returncode != code:
        die("%s: exit %s, expected %s; stdout %r stderr %r" % (name, r.returncode, code, r.stdout[-800:], r.stderr[-800:]))
    if stdout is not None and r.stdout != stdout:
        die("%s: stdout %r, expected %r" % (name, r.stdout[-800:], stdout[-800:]))
    if stderr_has is not None and stderr_has not in r.stderr:
        die("%s: stderr %r lacks %r" % (name, r.stderr[-800:], stderr_has))


def check_elf(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF" or data[16:20] != b"\x02\x00\x3e\x00":
        die("%s is not an x86-64 ELF executable" % path)
    for name in (b"KERNEL32", b"kernel32", b"ExitProcess", b".dll"):
        if name in data:
            die("%s contains the Windows name %r" % (path, name))


# --- Groups ---

STD_BASICS_OUT = ("149985000 -42 true 0000beef \u1ebf\n" + "\u011110 2 6\n").encode("utf-8")


def group_basic(ctx):
    for level in LEVELS:
        tag = level[1:]
        exe = ctx.build([program(ctx, "hello")], "hello" + tag, [level])
        check_elf(exe)
        expect("hello " + level, ctx.execute(exe), 7, "Xin ch\u00e0o th\u1ebf gi\u1edbi\n".encode("utf-8"))

        exe = ctx.build([program(ctx, "std_basics")], "std_basics" + tag, [level])
        expect("std_basics " + level, ctx.execute(exe), 0, STD_BASICS_OUT)

        exe = ctx.build([program(ctx, "files")], "files" + tag, [level])
        expect("files " + level, ctx.execute(exe), 0,
               "Xin ch\u00e0o th\u1ebf gi\u1edbi\nfiles done\n".encode("utf-8"))

        exe = ctx.build([program(ctx, "process")], "process" + tag, [level])
        args = ["m\u1ed9t", "a b"]
        r = ctx.execute(exe, args, env=["AX_LINUX_TEST=gi\u00e1 tr\u1ecb"])
        expect("process " + level, r, 33, "m\u1ed9t\na b\ngi\u00e1 tr\u1ecb\n".encode("utf-8"))

        exe = ctx.build([program(ctx, "host_services")], "host_services" + tag, [level])
        check_elf(exe)
        expect("host_services " + level, ctx.execute(exe), 0, b"host services ok\n")

        exe = ctx.build([program(ctx, "names")], "names" + tag, [level])
        expect("names " + level, ctx.execute(exe), 61, b"after\n")

        exe = ctx.build([program(ctx, "std_basics")], "hardened" + tag,
                        [level, "--hardened", "--stack-protector=none"])
        expect("hardened " + level, ctx.execute(exe), 0, STD_BASICS_OUT)

        exe = ctx.build([program(ctx, "panic")], "panic" + tag, [level])
        expect("panic " + level, ctx.execute(exe), 101, b"before\n", "l\u1ed7i c\u00f3 ch\u1ee7 \u00fd".encode("utf-8"))


# Existing run tests that only use std: their directives are the expected result.
REUSED = (
    "tests/run/simd/avx2_native/avx2_call_heavy.ax",
    "tests/run/simd/avx2_native/avx2_int_ops.ax",
    "tests/run/simd/avx2_native/avx2_float_ops.ax",
    "tests/run/simd/sse2_native/sse2_float_ops_cmp_mask.ax",
    "tests/run/simd/sse2_native/sse2_int_arith_sat_mul.ax",
    "tests/run/simd/sse2_native/sse2_abi_spill_memory.ax",
    "tests/run/simd/sse41_native/sse41_cli_flag.ax",
    "tests/run/float_const/scalar_bits.ax",
    "tests/run/float_const/expr_initializers.ax",
    "tests/std/float_fmt/fmt_shortest_f64.ax",
    "tests/std/float_fmt/parse_f64.ax",
    "tests/std/math/elementary.ax",
    "tests/std/num/int128_generic_dispatch.ax",
    "tests/run/index_128_range/in_range_128.ax",
)


def group_numeric(ctx):
    for rel in REUSED:
        src = os.path.join(ctx.root, *rel.split("/"))
        code, stdout = directives(src)
        name = os.path.splitext(os.path.basename(rel))[0]
        for level in LEVELS:
            exe = ctx.build([src], name + level[1:], [level] + build_flags(src))
            expect("%s %s" % (rel, level), ctx.execute(exe), code, stdout)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


MULTI = {
    "src/main.ax": """module main

use shapes.area
use std.io.println

fn main() -> i32 {
    println("Xin ch\u00e0o th\u1ebf gi\u1edbi")
    let a = area(6, 7)
    a
}
""",
    "src/shapes.ax": """module shapes

use std.path.is_separator
use std.io.println

pub fn area(w: i32, h: i32) -> i32 {
    if is_separator(47u8) {
        println("slash")
    }
    w * h
}
""",
    "axiom.toml": """[package]
name = "multi_linux"
""",
}


def group_multi(ctx):
    base = os.path.join(ctx.tmp, "multi")
    shutil.rmtree(base, ignore_errors=True)
    for rel, text in MULTI.items():
        write(os.path.join(base, *rel.split("/")), text)
    out = "Xin ch\u00e0o th\u1ebf gi\u1edbi\nslash\n".encode("utf-8")
    for level in LEVELS:
        tag = level[1:]
        normal = ctx.build([base], "multi" + tag, [level])
        check_elf(normal)
        expect("multi " + level, ctx.execute(normal), 42, out)
        files = [os.path.join(base, "src", "main.ax"), os.path.join(base, "src", "shapes.ax")]
        listed = ctx.build(files, "listed" + tag, [level])
        expect("listed " + level, ctx.execute(listed), 42, out)
        low = ctx.build([base], "low" + tag, [level, "--low-memory"])
        check_elf(low)
        expect("low-memory " + level, ctx.execute(low), 42, out)
        again = ctx.build([base], "again" + tag, [level])
        low2 = ctx.build([base], "lowagain" + tag, [level, "--low-memory"])
        # The image of `--low-memory` may differ from the default one (SPEC-76 AXS-MEM-007, SPEC-80 AXS-ELFS-056).
        for one, other in ((normal, again), (low, low2)):
            if read(other) != read(one):
                die("%s differs from %s at %s" % (other, one, level))


def read(path):
    with open(path, "rb") as f:
        return f.read()


EXAMPLE_INPUT = "Xin ch\u00e0o th\u1ebf gi\u1edbi\nhai ba th\u1ebf\n\nTH\u1ebe\n".encode("utf-8")
EXAMPLE_JSON = '{"t\u00ean": "An", "n": [1, 2.5e3, true, null], "o": {}}'.encode("utf-8")
EXAMPLES = (
    ("wc", ["input.txt"], None),
    ("wc", [], EXAMPLE_INPUT),
    ("grep", ["-n", "th\u1ebf", "input.txt"], None),
    ("grep", ["-c", "-i", "HAI", "input.txt"], None),
    ("grep", ["kh\u00f4ng c\u00f3", "input.txt"], None),
    ("json_fmt", ["input.json"], None),
    ("json_fmt", [], EXAMPLE_JSON),
    ("json_fmt", [], b"{\"a\": }"),
)


def group_examples(ctx):
    data = os.path.join(ctx.tmp, "example-data")
    os.makedirs(data, exist_ok=True)
    text = os.path.join(data, "input.txt")
    js = os.path.join(data, "input.json")
    with open(text, "wb") as f:
        f.write(EXAMPLE_INPUT)
    with open(js, "wb") as f:
        f.write(EXAMPLE_JSON)
    built = {}
    for name, args, stdin in EXAMPLES:
        if name not in built:
            src = os.path.join(ctx.root, "examples", name, "main.ax")
            built[name] = (ctx.build([src], name, ["-O1"]), ctx.build([src], name, ["-O1"], linux=False))
        linux, windows = built[name]
        r = ctx.execute(linux, args, stdin=stdin, files=[text, js])
        if WINDOWS:
            w = run([windows] + args, cwd=data, input=stdin if stdin is not None else b"")
            expect("example %s %s" % (name, args), r, w.returncode, w.stdout)
            if w.returncode == 0 and not w.stdout:
                die("example %s %s: no output" % (name, args))
        elif r.returncode not in (0, 1):
            die("example %s %s: exit %s %r" % (name, args, r.returncode, r.stderr))


def group_freestanding(ctx):
    for level in LEVELS:
        tag = level[1:]
        exe = ctx.build([program(ctx, "freestanding")], "freestanding" + tag, [level, "--profile", "freestanding"])
        check_elf(exe)
        expect("freestanding " + level, ctx.execute(exe), 5, "Xin ch\u00e0o th\u1ebf gi\u1edbi\n".encode("utf-8"))

        for name, code in (("entry_return", 42), ("panic_handler", 66)):
            exe = ctx.build([program(ctx, name)], name + tag, [level, "--profile", "freestanding"])
            expect(name + " " + level, ctx.execute(exe), code, b"")


GROUPS = {
    "freestanding": group_freestanding,
    "basic": group_basic,
    "numeric": group_numeric,
    "multi": group_multi,
    "examples": group_examples,
}


def main():
    if len(sys.argv) != 5 or sys.argv[4] not in GROUPS:
        die("usage: linux_x64.py <compiler> <root> <tmp> <group>")
    ctx = Ctx(sys.argv[1], sys.argv[2], sys.argv[3])
    try:
        GROUPS[sys.argv[4]](ctx)
    finally:
        ctx.cleanup()
    print("LINUX-X64 %s PASS %d builds %d runs" % (sys.argv[4], ctx.builds, ctx.runs))


if __name__ == "__main__":
    main()
