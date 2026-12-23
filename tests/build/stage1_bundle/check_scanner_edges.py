#!/usr/bin/env python3
"""T794 QA: edge cases of the function scanner and the stub rewriter (tools/bootstrap.py) behind the reduced stage-1
bundle: a wrong scan would cut the wrong region out of the compiler that axiom0 builds.

Usage: check_scanner_edges.py <compiler> <tmp> <root>

1. Braces, quotes and comment markers inside literals and comments never move a body's end; the rewritten program is
   compiled and run natively, and every function next to a stubbed one still computes its value.
2. Declarations without a body, `view`-returning functions and `main` are never stubbed, even when listed;
   same-named methods of one module are stubbed together.
3. Each stub reports its own id, also with five digits.
"""

import os
import subprocess
import sys

compiler, tmp, root = (os.path.abspath(p) for p in sys.argv[1:4])
sys.path.insert(0, os.path.join(root, "tools"))
import bootstrap  # noqa: E402


def expect(cond, what):
    if not cond:
        print("FAIL: %s" % what)
        sys.exit(1)


bundle = bootstrap.load_bundle_text(root)
PRELUDE = bundle[:bundle.index("\nmodule compiler.")] + "\n"

PROGRAM = """\
module m

struct A { pub v: i32 }
struct B { pub v: i32 }

impl A { pub fn get(self: view<Self>) -> i32 { self.v } }
impl B { pub fn get(self: view<Self>) -> i32 { self.v + 1 } }

fn pick(a: view<A>) -> view<A> { a }

fn cut_a(x: i32) -> i32 {
    // } a brace in a comment, and a quote "
    let s = "}} // not a comment {";
    let c = '}';
    let d = '\\'';
    if x > 0 { 1 } else { 2 }
}

fn keep_a() -> i32 { let s = "{ fn cut_b() {"; let c = '{'; 20 }

/* fn cut_a() { } */
fn cut_b(f: [3]u8) -> i32 { let e = "\\"}"; 5 }

fn keep_b() -> i32 { let a: [3]i32 = [1, 2, 3]; 18 + a[2] }

pub fn main() -> i32 {
    let a = A { v: 1 };
    keep_a() + keep_b() + pick(view(a)).v
}
"""


def build_and_run(text, name):
    src, exe = os.path.join(tmp, name + ".ax"), os.path.join(tmp, name + ".exe")
    with open(src, "wb") as f:
        f.write((PRELUDE + text).encode("utf-8"))
    r = subprocess.run([compiler, "build", src, "-o", exe, "--std-root", os.path.join(root, "std")],
                       cwd=tmp, capture_output=True)
    expect(r.returncode == 0, "%s does not compile: %s" % (name, r.stderr.decode("utf-8", "replace")[-2000:]))
    return subprocess.run([exe], cwd=tmp, capture_output=True, timeout=60)


r = build_and_run(PROGRAM, "original")
expect(r.returncode == 42, "original program: rc=%d" % r.returncode)

listed = {"m": {"cut_a", "cut_b", "get", "pick", "main"}}
text, stubbed = bootstrap.reduce_bundle(PROGRAM, listed)
expect(stubbed == ["m.get", "m.get", "m.cut_a", "m.cut_b"], "stubbed: %r" % stubbed)
for kept in ("{ a }", 'let s = "{ fn cut_b() {"; let c = \'{\'; 20 }',
             "/* fn cut_a() { } */", "keep_a() + keep_b()"):
    expect(kept in text, "lost or changed: %r" % kept)
for gone in ("not a comment", "self.v", 'let e ='):
    expect(gone not in text, "still there: %r" % gone)
r = build_and_run(text, "reduced")
expect(r.returncode == 42 and r.stderr == b"", "reduced program: rc=%d stderr=%r" % (r.returncode, r.stderr))

# a declaration without a body must not swallow the next function
decl = 'module m\nextern "system" {\n    fn GetTickCount() -> u32;\n}\nfn cut() -> i32 { 1 }\n'
expect([f["name"] for f in bootstrap.scan_functions(decl)] == ["cut"], "extern declaration mis-scanned")

# five-digit ids
r = build_and_run(PROGRAM.replace("keep_a() + keep_b()", "stub_12345() + keep_b()").replace(
    "struct A", "use _ax_stage1.__ax_stage1_stub\nfn stub_12345() -> i32 { __ax_stage1_stub(12345u32); loop {} }\n"
    "struct A", 1) + bootstrap._stage1_stub_module(), "five_digits")
expect(r.returncode == 97 and r.stderr == b"axiomc1: stage-1 stub reached #12345\n",
       "five digits: rc=%d stderr=%r" % (r.returncode, r.stderr))

print("T794 scanner edges OK")
