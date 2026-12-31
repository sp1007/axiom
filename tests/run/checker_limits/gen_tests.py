#!/usr/bin/env python3
"""Generate checker_limits run tests (T558n) just above old fixed limits."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def write(name: str, content: str) -> None:
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def gen_drop_deep20() -> None:
    expected = "d500 500" + "".join(f"d{i} " for i in range(20))
    lines = [
        "// test: run",
        f"// stdout: {expected}",
        "// T558n: value moved out of struct nested 20 deep; all 20 remaining destructors must run (old limit: depth 16).",
        "struct R { x: i32 }",
        'impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); } }',
        "fn eat(r: R) -> i32 { r.x }",
        "struct T0 { v: R, s: R }",
    ]
    for i in range(1, 20):
        lines.append(f"struct T{i} {{ v: T{i - 1}, s: R }}")
    expr = "T0 { v: R { x: 500 }, s: R { x: 0 } }"
    for i in range(1, 20):
        expr = f"T{i} {{ v: {expr}, s: R {{ x: {i} }} }}"
    proj = "t" + ".v" * 20
    lines.extend([
        "fn main() -> i32 {",
        f"    let t = {expr}",
        f"    let k = eat({proj})",
        "    print_int(k as i64)",
        "    0",
        "}",
        "",
    ])
    write("drop_deep20.ax", "\n".join(lines))


def gen_drop_deep34_generic() -> None:
    lines = [
        "// test: run",
        "// stdout: dropped 99",
        "// T558n: generic Drop struct nested 34 deep; Drop impl must be instantiated and run (old limit: depth 32 in mir/builder.ax).",
        "struct Leaf<T> { v: T }",
        'impl<T> Drop for Leaf<T> { fn drop(self: mut_view<Leaf<T>>) { print("dropped "); } }',
        "struct W0 { inner: Leaf<i32> }",
    ]
    for i in range(1, 34):
        lines.append(f"struct W{i} {{ inner: W{i - 1} }}")
    expr = "W0 { inner: Leaf<i32> { v: 99 } }"
    for i in range(1, 34):
        expr = f"W{i} {{ inner: {expr} }}"
    lines.extend([
        "fn main() -> i32 {",
        "    {",
        f"        let w = {expr}",
        "    }",
        "    print_int(99i64)",
        "    0",
        "}",
        "",
    ])
    write("drop_deep34_generic_ok.ax", "\n".join(lines))


def gen_send_recursive_ptr_ok() -> None:
    lines = [
        "// test: run",
        "// stdout: 42",
        "// T558n: cyclic type through raw pointer with explicit unsafe impl Send terminates in visited-set check.",
        "use std.thread.spawn",
        "struct Node { val: i32, next: *const Node }",
        "unsafe impl Send for Node {}",
        "fn main() -> i32 {",
        "    let n = Node { val: 42, next: 0 as *const Node }",
        "    let h = spawn(|| -> i32 { n.val })",
        "    let r = match h.join() {",
        "        Result.Ok(v) => v,",
        "        Result.Err(_) => -1,",
        "    }",
        "    print_int(r as i64)",
        "    0",
        "}",
        "",
    ]
    write("send_recursive_ptr_ok.ax", "\n".join(lines))


def gen_nested_generic_100() -> None:
    # T599j: a call with 100 nested generic arguments parses (the split-token
    # buffer used to give up after 8 `>>` splits and report a chained comparison).
    ty = "Nil"
    for _ in range(100):
        ty = f"Cons<{ty}>"
    lines = [
        "// test: run",
        "// stdout: 42\\n",
        "// T599j: 100 nested generic arguments in one call.",
        "struct Nil { x: i32 }",
        "struct Cons<T> { t: T }",
        "fn pick<T>() -> i32 { 42 }",
        f"fn main() -> i32 {{ print_int(pick<{ty}>() as i64); print(\"\\n\"); 0 }}",
        "",
    ]
    write("nested_generic_100.ax", "\n".join(lines))


def main() -> None:
    gen_drop_deep20()
    gen_drop_deep34_generic()
    gen_send_recursive_ptr_ok()
    gen_nested_generic_100()


if __name__ == "__main__":
    main()
