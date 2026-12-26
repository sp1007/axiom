#!/usr/bin/env python3
"""Generate checker_limits UI tests (T558n) just above old fixed limits."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def write(name: str, content: str) -> None:
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def gen_send_deep40() -> None:
    lines = [
        "// test: ui",
        "// T558n: non-Send raw pointer inside 40 nested structs captured by spawn (old limit: depth 16/32).",
        "use std.thread.spawn",
        "struct T0 { v: *const i32, k: i32 }",
    ]
    for i in range(1, 40):
        lines.append(f"struct T{i} {{ v: T{i - 1}, k: i32 }}")
    expr = "T0 { v: p, k: 1 }"
    for i in range(1, 40):
        expr = f"T{i} {{ v: {expr}, k: 1 }}"
    lines.append(f"fn mk(p: *const i32) -> T39 {{ {expr} }}")
    lines.extend([
        "fn main() -> i32 {",
        "    let t = mk(0 as *const i32)",
        "    let h = spawn(|| -> i32 { //~ ERROR AX_CONC_CAPTURE_NOT_SEND",
        "        let q = t",
        "        0",
        "    })",
        "    0",
        "}",
        "",
    ])
    write("send_deep40_err.ax", "\n".join(lines))


def gen_gen_vars257() -> None:
    lines = [
        "// test: ui",
        "// T558n: generator with 257 locals holding raw pointer across yield, moved to spawn (old limit: 256 vars).",
        "fn spawn<F: FnOnce + Send>(f: F) -> i32 { f() }",
        "gen fn g(p: i32) -> Yield<i32> {",
    ]
    for i in range(257):
        lines.append(f"    let a{i}: i32 = {i}")
    lines.append("    let q = 0 as *const i32")
    lines.append("    yield 1")
    for i in range(257):
        lines.append(f"    let _u{i} = a{i}")
    lines.append("    let _ = q")
    lines.append("}")
    lines.extend([
        "fn main() -> i32 {",
        "    let x = g(1)",
        "    let _ = spawn(|| -> i32 { //~ ERROR AX_CONC_CAPTURE_NOT_SEND",
        "        let _m = x",
        "        0",
        "    })",
        "    return 0",
        "}",
        "",
    ])
    write("gen_vars257_not_send_err.ax", "\n".join(lines))


def gen_gen_yield130() -> None:
    lines = [
        "// test: ui",
        "// T558n: view of local variable across the 131st yield in a generator (old limit: 128 yields).",
        "struct R { x: i32 }",
        "impl Drop for R { fn drop(self: mut_view<R>) { } }",
        "gen fn g(p: i32) -> Yield<i32> {",
        "    let r = R { x: 1 }",
    ]
    for i in range(130):
        lines.append(f"    yield {i}")
    lines.extend([
        "    let v = view(r)",
        "    yield 7 //~ ERROR AX_GEN_SELF_BORROW_ACROSS_YIELD",
        "    let z = v.x",
        "}",
        "fn main() -> i32 { 0 }",
        "",
    ])
    write("gen_yield130_view_err.ax", "\n".join(lines))


def gen_gen_state66() -> None:
    lines = [
        "// test: ui",
        "// T558n: generator with 66 live locals across yield, 66th non-Send (old limit: 64 state types).",
        "use std.thread.spawn",
        "gen fn g(p: i32) -> Yield<i32> {",
    ]
    for i in range(66):
        lines.append(f"    let a{i}: i32 = {i}")
    lines.append("    let q = 0 as *const i32")
    lines.append("    yield 1")
    for i in range(66):
        lines.append(f"    let _u{i} = a{i}")
    lines.append("    let _ = q")
    lines.append("}")
    lines.extend([
        "fn main() -> i32 {",
        "    let x = g(1)",
        "    let h = spawn(|| -> i32 { //~ ERROR AX_CONC_CAPTURE_NOT_SEND",
        "        let _m = x",
        "        0",
        "    })",
        "    0",
        "}",
        "",
    ])
    write("gen_state66_not_send_err.ax", "\n".join(lines))


def gen_spawn_move66() -> None:
    lines = [
        "// test: ui",
        "// T558n: 66 non-Copy values moved into spawn closures, 66th used after move (old limit: 64 in SpawnMoveTracker).",
        "use std.thread.spawn",
        "struct Boxed { v: i32 }",
        "impl Drop for Boxed { fn drop(self: mut_view<Boxed>) {} }",
        "fn main() -> i32 {",
    ]
    for i in range(66):
        lines.append(f"    let b{i} = Boxed {{ v: {i} }}")
        lines.append(f"    let _h{i} = spawn(|| -> i32 {{ let _t = b{i}; 0 }})")
    lines.extend([
        "    let _bad = b65 //~ ERROR AX_MOVE_USE_AFTER_MOVE",
        "    0",
        "}",
        "",
    ])
    write("spawn_move66_err.ax", "\n".join(lines))


def gen_cap_reborrow18() -> None:
    lines = [
        "// test: ui",
        "// T558n: chain of 18 reborrows holding root borrowed (old limit: depth 16 in cap_holder_is_live_strict).",
        "fn main() -> i32 {",
        "    let mut x: i32 = 1",
        "    let v0 = view(x)",
    ]
    for i in range(1, 18):
        lines.append(f"    let v{i} = view(*v{i - 1})")
    lines.extend([
        "    x = 2 //~ ERROR AX_CAP_CONFLICT_MUT",
        "    *v17",
        "}",
        "",
    ])
    write("cap_reborrow18_conflict_err.ax", "\n".join(lines))


def gen_gen_deep14_view() -> None:
    lines = [
        "// test: ui",
        "// T558n: view nested 14 structs deep held across yield (old limit: depth 12 in gen_type_contains_view_rec).",
        "struct R { x: i32 }",
        "struct V0 { v: view<R> }",
    ]
    for i in range(1, 14):
        lines.append(f"struct V{i} {{ v: V{i - 1} }}")
    expr = "V0 { v: view(r) }"
    for i in range(1, 14):
        expr = f"V{i} {{ v: {expr} }}"
    proj = "w" + ".v" * 14 + ".x"
    lines.extend([
        "gen fn g(p: i32) -> Yield<i32> {",
        "    let r = R { x: 1 }",
        f"    let w = {expr}",
        "    yield 1 //~ ERROR AX_GEN_SELF_BORROW_ACROSS_YIELD",
        f"    let _z = {proj}",
        "}",
        "fn main() -> i32 { 0 }",
        "",
    ])
    write("gen_deep14_view_err.ax", "\n".join(lines))


def main() -> None:
    gen_send_deep40()
    gen_gen_vars257()
    gen_gen_yield130()
    gen_gen_state66()
    gen_gen_deep14_view()
    gen_spawn_move66()
    gen_cap_reborrow18()


if __name__ == "__main__":
    main()
