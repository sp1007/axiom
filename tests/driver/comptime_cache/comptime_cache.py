#!/usr/bin/env python3
"""Driver test for T578: production comptime result cache (REQ-CTM-041, SPEC-60 AXS-CTM-022)."""
import os
import re
import shutil
import struct
import subprocess
import sys

AXIOM = sys.argv[1]
TMP = sys.argv[2]

STATS_RE = re.compile(
    r"comptime-cache:\s+hits=(\d+)\s+misses=(\d+)\s+stores=(\d+)\s+"
    r"uncacheable=(\d+)\s+rejected=(\d+)\s+corrupt=(\d+)"
)


def parse_stats(stdout: str) -> dict:
    m = STATS_RE.search(stdout)
    assert m is not None, f"missing comptime-cache stats line in stdout:\n{stdout}"
    return {
        "hits": int(m.group(1)),
        "misses": int(m.group(2)),
        "stores": int(m.group(3)),
        "uncacheable": int(m.group(4)),
        "rejected": int(m.group(5)),
        "corrupt": int(m.group(6)),
    }


def run_cmd(args, env=None, check=True):
    e = os.environ.copy()
    if env:
        e.update(env)
    return subprocess.run(args, capture_output=True, text=True, env=e, check=check)


def fresh_dir(name: str) -> str:
    d = os.path.join(TMP, name)
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)
    return d


def test_basic_warm_and_parity():
    cdir = fresh_dir("basic_cache")
    src = os.path.join(TMP, "basic.ax")
    with open(src, "w", encoding="utf-8") as f:
        f.write(
            "module basic_cache_test\n"
            "use std.core.host.write\n"
            "@intrinsic unsafe fn address_of<T>(v: T) -> *const T { 0 as *const T }\n"
            "comptime fn fib(n: u32) -> u32 {\n"
            "    if n <= 1u32 { return n }\n"
            "    fib(n - 1u32) + fib(n - 2u32)\n"
            "}\n"
            "const A: u32 = fib(10u32)\n"
            "static B: u32 = fib(8u32)\n"
            "const UNREL: u32 = 42u32\n"
            "fn main() -> i32 {\n"
            "    if A != 55u32 { return 1 }\n"
            "    if B != 21u32 { return 2 }\n"
            "    if UNREL != 42u32 { return 3 }\n"
            "    let msg: [3]u8 = [79u8, 75u8, 10u8]\n"
            "    let _ = unsafe { write(1i64, address_of(msg[0]), 3) }\n"
            "    0\n"
            "}\n"
        )

    # Cold run
    r1 = run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src])
    s1 = parse_stats(r1.stdout)
    assert s1["misses"] >= 3 and s1["stores"] >= 3 and s1["hits"] == 0, f"unexpected cold stats: {s1}"
    assert os.path.isfile(os.path.join(cdir, "comptime.cache")), "comptime.cache image not written"

    # Warm run via CLI flag
    r2 = run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src])
    s2 = parse_stats(r2.stdout)
    assert s2["hits"] >= 3 and s2["misses"] == 0, f"unexpected warm stats: {s2}"

    # Warm run via AXIOM_COMPTIME_CACHE env var
    r3 = run_cmd([AXIOM, "inspect", "--emit=comptime-stats", src], env={"AXIOM_COMPTIME_CACHE": cdir})
    s3 = parse_stats(r3.stdout)
    assert s3["hits"] >= 3 and s3["misses"] == 0, f"unexpected env warm stats: {s3}"

    # Byte-identical stdout/exit across uncached/cached build & interp
    exe_uncached = os.path.join(TMP, "basic_uncached.exe")
    exe_cached = os.path.join(TMP, "basic_cached.exe")
    run_cmd([AXIOM, "build", "-o", exe_uncached, src])
    run_cmd([AXIOM, "build", f"--comptime-cache={cdir}", "-o", exe_cached, src])
    out_u = run_cmd([exe_uncached])
    out_c = run_cmd([exe_cached])
    out_iu = run_cmd([AXIOM, "run", "--interp", src])
    out_ic = run_cmd([AXIOM, "run", "--interp", f"--comptime-cache={cdir}", src])
    assert out_u.stdout == out_c.stdout == out_iu.stdout == out_ic.stdout == "OK\n", (
        f"parity mismatch: {out_u.stdout!r} {out_c.stdout!r} {out_iu.stdout!r} {out_ic.stdout!r}"
    )


def write_dep_prog(path: str, callee_add: int, base_const: int):
    with open(path, "w", encoding="utf-8") as f:
        f.write(
            "module dep_test\n"
            f"const BASE: i32 = {base_const}\n"
            f"comptime fn helper(x: i32) -> i32 {{ x + {callee_add} }}\n"
            "const DEP: i32 = helper(BASE)\n"
            "const UNREL: i32 = 999\n"
            "fn main() -> i32 { if DEP >= 0 && UNREL == 999 { 0 } else { 1 } }\n"
        )


def test_invalidations():
    cdir = fresh_dir("inv_cache")
    src = os.path.join(TMP, "dep.ax")
    write_dep_prog(src, callee_add=1, base_const=10)

    s0 = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert s0["misses"] == 3 and s0["hits"] == 0, f"seed: {s0}"

    # 1. Edit transitive callee body -> DEP misses, BASE and UNREL hit
    write_dep_prog(src, callee_add=2, base_const=10)
    s1 = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert s1["misses"] >= 1 and s1["hits"] >= 1, f"callee edit invalidation: {s1}"
    exe = os.path.join(TMP, "dep_callee.exe")
    run_cmd([AXIOM, "build", f"--comptime-cache={cdir}", "-o", exe, src])
    run_cmd([exe])

    # 2. Edit BASE const -> BASE and DEP miss, UNREL stays a hit
    write_dep_prog(src, callee_add=2, base_const=20)
    s2 = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert s2["misses"] >= 2 and s2["hits"] >= 1, f"const edit invalidation: {s2}"

    # Warm baseline for CLI-dimension invalidations
    run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src])

    # 3. Target features change -> all miss
    s3 = parse_stats(run_cmd([
        AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}",
        "--target-features=sse4.2", src,
    ]).stdout)
    assert s3["misses"] == 3 and s3["hits"] == 0, f"target-features invalidation: {s3}"

    # 4. Safety profile change -> all miss
    s4 = parse_stats(run_cmd([
        AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}",
        "--safety-profile=safe", src,
    ]).stdout)
    assert s4["misses"] == 3 and s4["hits"] == 0, f"safety-profile invalidation: {s4}"

    # 5. Declared env external input change -> all miss
    s5 = parse_stats(run_cmd([
        AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}",
        "--comptime-env=FOO=1", src,
    ]).stdout)
    assert s5["misses"] == 3 and s5["hits"] == 0, f"comptime-env invalidation: {s5}"
    s5b = parse_stats(run_cmd([
        AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}",
        "--comptime-env=FOO=2", src,
    ]).stdout)
    assert s5b["misses"] == 3 and s5b["hits"] == 0, f"comptime-env change invalidation: {s5b}"

    # 6. Capability policy change -> all miss
    s6 = parse_stats(run_cmd([
        AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}",
        "--comptime-cap-policy=strict", src,
    ]).stdout)
    assert s6["misses"] == 3 and s6["hits"] == 0, f"cap-policy invalidation: {s6}"


def test_corrupt_and_rejected():
    cdir = fresh_dir("corrupt_cache")
    src = os.path.join(TMP, "corrupt.ax")
    with open(src, "w", encoding="utf-8") as f:
        f.write(
            "module corrupt_test\n"
            "const A: i32 = 111\n"
            "const B: i32 = 222\n"
            "fn main() -> i32 { if A + B == 333 { 0 } else { 1 } }\n"
        )
    img_path = os.path.join(cdir, "comptime.cache")
    run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src])
    orig = bytearray(open(img_path, "rb").read())
    assert len(orig) > 48

    # 1. Flip one byte in the first entry's payload -> that entry is corrupt/miss, other hits
    first_len = struct.unpack_from("<Q", orig, 16 + 16)[0]
    assert first_len > 0
    flipped = bytearray(orig)
    flipped[16 + 32] ^= 0xFF
    with open(img_path, "wb") as f:
        f.write(flipped)
    sf = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert sf["corrupt"] >= 1 and sf["misses"] >= 1 and sf["hits"] >= 1, f"flipped byte stats: {sf}"
    exe = os.path.join(TMP, "corrupt_ok.exe")
    run_cmd([AXIOM, "build", f"--comptime-cache={cdir}", "-o", exe, src])
    run_cmd([exe])

    # 2. Truncated image -> rejected as a whole (rejected == 1), build correct
    with open(img_path, "wb") as f:
        f.write(orig[:20])
    st = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert st["rejected"] == 1 and st["hits"] == 0, f"truncated image stats: {st}"

    # 3. Bad-magic image -> rejected as a whole (rejected == 1), build correct
    bad = bytearray(orig)
    bad[0] ^= 0xAA
    with open(img_path, "wb") as f:
        f.write(bad)
    sb = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert sb["rejected"] == 1 and sb["hits"] == 0, f"bad-magic image stats: {sb}"

    # 4. Empty 0-byte image -> rejected as a whole (rejected == 1), build correct
    with open(img_path, "wb") as f:
        pass
    se = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert se["rejected"] == 1 and se["hits"] == 0, f"empty image stats: {se}"


def test_diagnostics_not_cached():
    cdir = fresh_dir("diag_cache")
    panic_src = os.path.join(TMP, "ctm_panic.ax")
    with open(panic_src, "w", encoding="utf-8") as f:
        f.write(
            "module ctm_panic_test\n"
            "@intrinsic fn panic(msg: str) {}\n"
            "const GOOD: i32 = 7\n"
            "comptime fn boom() -> i32 { panic(\"boom\"); 0 }\n"
            "const BAD: i32 = boom()\n"
            "fn main() -> i32 { GOOD }\n"
        )
    p1 = run_cmd([AXIOM, "check", f"--comptime-cache={cdir}", panic_src], check=False)
    p2 = run_cmd([AXIOM, "check", f"--comptime-cache={cdir}", panic_src], check=False)
    assert p1.returncode != 0 and p2.returncode != 0
    assert "AX_CTM_PANIC" in p1.stderr and "AX_CTM_PANIC" in p2.stderr, f"panic diags: {p1.stderr!r} / {p2.stderr!r}"
    assert p1.stderr == p2.stderr, "panic diagnostic differed between cold and warm cache"

    limit_src = os.path.join(TMP, "ctm_limit.ax")
    with open(limit_src, "w", encoding="utf-8") as f:
        f.write(
            "module ctm_limit_test\n"
            "const GOOD: i32 = 7\n"
            "comptime fn spin() -> i32 { let mut x: i32 = 0; while true { x = x + 1 }; x }\n"
            "const BAD: i32 = spin()\n"
            "fn main() -> i32 { GOOD }\n"
        )
    l1 = run_cmd([AXIOM, "check", f"--comptime-cache={cdir}", limit_src], check=False)
    l2 = run_cmd([AXIOM, "check", f"--comptime-cache={cdir}", limit_src], check=False)
    assert l1.returncode != 0 and l2.returncode != 0
    assert ("AX_CTM_STEP_LIMIT" in l1.stderr or "AX_CONST_EVAL_LIMIT" in l1.stderr), f"limit diag: {l1.stderr!r}"
    assert l1.stderr == l2.stderr, "step-limit diagnostic differed between cold and warm cache"


def test_adversarial_transitive_and_trailing_garbage():
    cdir = fresh_dir("adv_cache")
    src = os.path.join(TMP, "adv_trans.ax")
    exe = os.path.join(TMP, "adv_trans.exe")

    def write_two_hop(path: str, inner_val: int):
        with open(path, "w", encoding="utf-8") as f:
            f.write(
                "module adv_trans_test\n"
                f"comptime fn inner() -> i32 {{ {inner_val} }}\n"
                "comptime fn outer() -> i32 { inner() + 10 }\n"
                "const DEP: i32 = outer()\n"
                "const UNREL: i32 = 77\n"
                "fn main() -> i32 { DEP }\n"
            )

    # Seed with inner() = 7 -> DEP = 17
    write_two_hop(src, 7)
    s0 = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert s0["misses"] == 2 and s0["hits"] == 0, f"adv seed: {s0}"
    run_cmd([AXIOM, "build", f"--comptime-cache={cdir}", "-o", exe, src])
    assert run_cmd([exe], check=False).returncode == 17

    # Edit only the 2-hop transitive callee inner() -> DEP must miss and return 52, UNREL must stay a hit
    write_two_hop(src, 42)
    s1 = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert s1["misses"] == 1 and s1["hits"] == 1, f"2-hop callee invalidation: {s1}"
    run_cmd([AXIOM, "build", f"--comptime-cache={cdir}", "-o", exe, src])
    assert run_cmd([exe], check=False).returncode == 52

    # Appending trailing garbage bytes to a valid cache image must reject the whole image
    img_path = os.path.join(cdir, "comptime.cache")
    orig = open(img_path, "rb").read()
    with open(img_path, "wb") as f:
        f.write(orig + b"\xde\xad\xbe\xef")
    st = parse_stats(run_cmd([AXIOM, "inspect", "--emit=comptime-stats", f"--comptime-cache={cdir}", src]).stdout)
    assert st["rejected"] == 1 and st["hits"] == 0, f"trailing garbage stats: {st}"


def main():
    test_basic_warm_and_parity()
    test_invalidations()
    test_corrupt_and_rejected()
    test_diagnostics_not_cached()
    test_adversarial_transitive_and_trailing_garbage()
    print("comptime_cache driver suite OK")


if __name__ == "__main__":
    main()
