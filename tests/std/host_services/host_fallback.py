#!/usr/bin/env python3
"""T651e: no host function may silently run its default body in native code.

Usage (exec manifest): host_fallback.py <compiler> <root> <tmp>

A call of `std.core.host.X` reaches the provider `__ax_host_X` only if the compiler knows X as a host function; an
unknown one runs the default body of `host.ax`, with no diagnostic. This script reads every `@intrinsic` and
`@lang("host_intrinsic")` function of `std/core/host.ax`, gives the program a provider of its own for each, calls each
one and checks that the provider ran. A new host function is covered without a change here.
"""

import os
import re
import subprocess
import sys

ARGUMENTS = {
    "usize": "0", "u32": "0u32", "u16": "0u16", "i64": "0i64", "i32": "0", "u64": "0u64",
    "*mut u8": "0 as *mut u8", "*const u8": "0 as *const u8", "*mut u64": "0 as *mut u64",
    "*mut i64": "0 as *mut i64", "*const u32": "0 as *const u32", "fn(*mut u8) -> i64": "nothing",
}

DECLARATION = re.compile(
    r'^@(?:intrinsic|lang\("host_intrinsic"\))\npub (unsafe )?fn (\w+)\((.*)\)(?: -> ([^{]+))? \{', re.M)


def die(message):
    print("HOST-FALLBACK FAIL " + message)
    sys.exit(1)


def split_parameters(text):
    """The types of `a: T, b: fn(U) -> V`."""
    parts, depth, current = [], 0, ""
    for c in text:
        depth += c == "("
        depth -= c == ")"
        if c == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += c
    if current.strip():
        parts.append(current)
    return [p.split(":", 1)[1].strip() for p in parts]


def program(host):
    with open(host, encoding="utf-8") as f:
        text = f.read().replace("\r\n", "\n")
    functions = DECLARATION.findall(text)
    attributes = len(re.findall(r'^@(?:intrinsic|lang\("host_intrinsic"\))', text, re.M))
    if len(functions) != attributes or attributes < 40:
        die("read %d of %d host functions of %s" % (len(functions), attributes, host))
    uses, providers, calls = [], [], []
    for index, (unsafe, name, parameters, result) in enumerate(functions):
        types = split_parameters(parameters)
        unknown = [t for t in types if t not in ARGUMENTS]
        if unknown:
            die("%s: no test argument for %s; add one to this script" % (name, unknown))
        uses.append("use std.core.host.%s as h%d" % (name, index))
        signature = ", ".join("p%d: %s" % (i, t) for i, t in enumerate(types))
        result = result.strip()
        body = "    CALLED = %d;\n" % (index + 1)
        if result.startswith("*"):
            body += "    0 as %s\n" % result
        elif result:
            body += "    0\n"
        providers.append("pub %sfn __ax_host_%s(%s)%s {\n    unsafe {\n    %s    }\n}\n" % (
            unsafe or "", name, signature, " -> " + result if result else "", body.replace("\n    ", "\n        ")))
        arguments = ", ".join(ARGUMENTS[t] for t in types)
        calls.append('    CALLED = 0;\n    let r%d = h%d(%s);\n    report(%d, "%s\\n");\n' % (
            index, index, arguments, index + 1, name) if result else
            '    CALLED = 0;\n    h%d(%s);\n    report(%d, "%s\\n");\n' % (index, arguments, index + 1, name))
    source = "\n".join(uses) + "\n\nstatic mut CALLED: i64 = 0i64;\n\n" + "\n".join(providers) + """
fn nothing(context: *mut u8) -> i64 {
    0
}

unsafe fn report(expected: i64, name: Str) {
    if CALLED != expected {
        print("FALLBACK ");
    } else {
        print("provider ");
    }
    print(name);
}

pub fn main() -> i32 {
    unsafe {
""" + "".join(calls) + "    }\n    0\n}\n"
    return source, [name for _, name, _, _ in functions]


def main():
    compiler, root, tmp = sys.argv[1:4]
    text, names = program(os.path.join(root, "std", "core", "host.ax"))
    source = os.path.join(tmp, "host_fallback.ax")
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    want = ["provider " + n for n in names]
    for opt in ("-O0", "-O1"):
        exe = os.path.join(tmp, "host_fallback%s.exe" % opt)
        r = subprocess.run([compiler, "build", source, opt, "-o", exe, "--std-root", os.path.join(root, "std")],
                           cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        if r.returncode != 0:
            die("compile %s: exit %s\n%s" % (opt, r.returncode, r.stdout.decode("utf-8", "replace")))
        r = subprocess.run([exe], cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        got = r.stdout.decode("utf-8", "replace").splitlines()
        if r.returncode != 0 or got != want:
            die("%s: exit %s; not reaching the provider: %s" %
                (opt, r.returncode, [g for g in got if not g.startswith("provider ")] or got[-5:]))
    print("HOST-FALLBACK PASS %d functions" % len(names))


if __name__ == "__main__":
    main()
