"""QA T558k: every way to reach a default body, in every kind of output, is refused once and leaves no file.

usage: qa_routes.py <compiler> <std root> <tmp dir>
"""

import os
import re
import subprocess
import sys

PRE = """struct R {
    x: i32,
}

impl Drop for R {
    fn drop(self: mut_view<Self>) {}
}

struct H<T> {
    v: T,
}

struct S {
    n: i32,
}

fn eat<T>(w: T) {}

"""
BODY = """        let r = H<R> { v: R { x: k } }
        eat(r.v)
        eat(r.v)
"""
GO = "trait G {\n    fn go(self: view<Self>, k: i32) {\n" + BODY + "    }\n}\n\n"
MOVED = "AX_MOVE_USE_AFTER_MOVE"

ROUTES = {
    "static_method": (
        "trait G {\n    fn go(k: i32) {\n" + BODY + "    }\n}\n\nimpl G for S {}\n",
        "S.go(7)", MOVED),
    "generic_impl": (GO + "impl<T> G for H<T> {}\n", "let h = H<i32> { v: 1 }\n    h.go(7)", MOVED),
    "bound_in_generic_fn": (
        GO + "impl G for S {}\n\nfn f<X: G>(x: view<X>) {\n    x.go(7)\n}\n",
        "let s = S { n: 1 }\n    f(view(s))", MOVED),
    "drop_glue": (
        GO + "impl G for S {}\n\nimpl Drop for S {\n    fn drop(self: mut_view<Self>) {\n        self.go(7)\n    }\n}\n",
        "let h = H<S> { v: S { n: 1 } }", MOVED),
    "default_calls_generic_default": (
        "trait G {\n    fn a<T>(self: view<Self>, t: T) {\n        self.b(t)\n    }\n\n"
        "    fn b<T>(self: view<Self>, t: T) {\n        let p = (t, 1)\n        eat(p.0)\n        eat(p.0)\n    }\n}\n\n"
        "impl G for S {}\n",
        "let s = S { n: 1 }\n    s.a(R { x: 7 })", MOVED),
    "loop": (
        "trait G {\n    fn go(self: view<Self>, u: H<R>) {\n        let mut i = 0\n        while i < 2 {\n"
        "            eat(u.v)\n            i = i + 1\n        }\n    }\n}\n\nimpl G for S {}\n",
        "let s = S { n: 1 }\n    s.go(H<R> { v: R { x: 7 } })", MOVED),
    "three_types": (
        GO + "impl G for S {}\n\nimpl G for i32 {}\n\nimpl G for R {}\n",
        "let s = S { n: 1 }\n    s.go(7)\n    let k: i32 = 3\n    k.go(8)\n    let r = R { x: 1 }\n    r.go(9)", MOVED),
    "view_of_dead_local": (
        "trait G {\n    fn go(self: view<Self>, k: i32) -> view<i32> {\n        let a = k\n        view(a)\n    }\n}\n\n"
        "impl G for S {}\n",
        "let s = S { n: 1 }\n    let q = *s.go(7)", "AX_CAP_OUTLIVES_OWNER"),
}
KINDS = [["-O0"], ["-O1"], ["--low-memory", "-O1"], ["--kind", "obj"], ["--kind", "lib"], ["--kind", "dll"]]
# A static library holds no instance of a generic (the symbol stays undefined), so there is no body to refuse in it.
NOT_IN_LIB = ("generic_impl", "default_calls_generic_default")


def main():
    compiler, std_root, tmp = sys.argv[1:4]
    os.makedirs(tmp, exist_ok=True)
    bad = []
    count = 0
    for name, (items, stmts, code) in ROUTES.items():
        src = os.path.join(tmp, name + ".ax")
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(PRE + items + "\npub fn entry() {\n    " + stmts + "\n}\n\nfn main() {\n    entry()\n}\n")
        for n, flags in enumerate(KINDS):
            if "lib" in flags and name in NOT_IN_LIB:
                continue
            count += 1
            out = os.path.join(tmp, "%s_%d.out" % (name, n))
            r = subprocess.run([compiler, "build", *flags, "--std-root", std_root, "-o", out, src], capture_output=True)
            codes = re.findall(r"error\[(\w+)\]", r.stderr.decode("utf-8", "replace"))
            if r.returncode != 1 or codes != [code] or os.path.exists(out):
                bad.append("%s %s: exit %d, errors %s, output file %s" % (
                    name, " ".join(flags), r.returncode, codes, os.path.exists(out)))
    sys.stdout.buffer.write((("\n".join(bad) if bad else "refused %d" % count) + "\n").encode("utf-8"))
    return 1 if bad else 0


sys.exit(main())
