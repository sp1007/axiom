#!/usr/bin/env python3
"""QA adversarial oracle for T478 (SPEC-44 §4 AXS-CPU-013, 030..034):
1. 4-clone scrambled priority total order: avx2_fma > avx2 > sse4_2 > sse4_1 > default.
2. Partial static satisfaction (--target-feature=+sse4.1): runtime check for avx2_fma,
   static fallthrough to sse4_1 (no default call), and interp UB trap under sse2.
3. Native -O1 objdump verification: YMM+VZEROUPPER confined to avx2_fma clone;
   no YMM/VZEROUPPER leaked into dispatcher or default clone; static dispatch drops
   detected_feature_mask relocation.
4. Additional negative attribute validation cases (implication-DAG duplicate, baseline-only,
   negation, duplicate @multiversion, non-string arg, duplicate default, @intrinsic).
"""
import os
import re
import shutil
import subprocess
import sys


def run_cmd(args, cwd):
    return subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=120,
    )


def write_ax(path, content):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


SCRAMBLED_4CLONE_SRC = r'''use std.simd.f32x8
use std.arch.detect.detected_feature_mask

@multiversion("sse4.1", "avx2", "fma,avx2", "sse4.2")
pub fn quad_dot(a: f32x8, b: f32x8, c: f32x8) -> f32 {
    let v = a.fma(b, c)
    v.reduce_add()
}

fn main() -> i32 {
    let _ = detected_feature_mask()
    let a = f32x8.splat(1.5f32)
    let b = f32x8.splat(2.0f32)
    let c = f32x8.splat(0.5f32)
    quad_dot(a, b, c) as i32
}
'''

PARTIAL_STATIC_SRC = r'''use std.simd.f32x8
use std.arch.detect.detected_feature_mask

@multiversion("avx2,fma", "sse4.1")
pub fn partial_dot(a: f32x8, b: f32x8, c: f32x8) -> f32 {
    let v = a.fma(b, c)
    v.reduce_add()
}

fn main() -> i32 {
    let _ = detected_feature_mask()
    let a = f32x8.splat(1.5f32)
    let b = f32x8.splat(2.0f32)
    let c = f32x8.splat(0.5f32)
    // (1.5 * 2.0 + 0.5) * 8 = 28.0
    partial_dot(a, b, c) as i32
}
'''


def check_diag(compiler, std_root, tmp_dir, root, name, src, want_code):
    p = os.path.join(tmp_dir, f"adv_neg_{name}.ax")
    write_ax(p, src)
    r = run_cmd([compiler, "check", "--std-root", std_root, p], root)
    out = (r.stdout + r.stderr).decode("utf-8", errors="replace")
    if r.returncode == 0 or want_code not in out:
        print(f"FAIL adv_neg_{name}: expected {want_code}, rc={r.returncode}\n{out}", file=sys.stderr)
        return False
    return True


def main():
    if len(sys.argv) < 4:
        print("usage: multiversion_adversarial_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = sys.argv[1]
    tmp_dir = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")
    os.makedirs(tmp_dir, exist_ok=True)

    # 1. 4-clone scrambled priority total order (AXS-CPU-033)
    quad_ax = os.path.join(tmp_dir, "quad_dot.ax")
    write_ax(quad_ax, SCRAMBLED_4CLONE_SRC)
    for emit in ("mir", "lir"):
        r = run_cmd([compiler, "inspect", f"--emit={emit}", "--std-root", std_root, quad_ax], root)
        txt = r.stdout.decode("utf-8", errors="replace")
        if r.returncode != 0:
            print(f"FAIL quad emit={emit}: rc={r.returncode}\n{r.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
            return 1
        headers = [
            "// fn quad_dot [multiversion:dispatcher] target_features=sse,sse2",
            "// fn quad_dot$mv$avx2_fma [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2,fma",
            "// fn quad_dot$mv$avx2 [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2",
            "// fn quad_dot$mv$sse4_2 [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt",
            "// fn quad_dot$mv$sse4_1 [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1",
            "// fn quad_dot$mv$default [multiversion:clone] target_features=sse,sse2",
        ]
        positions = []
        for h in headers:
            idx = txt.find(h)
            if idx < 0:
                print(f"FAIL quad emit={emit} missing header: {h}", file=sys.stderr)
                return 1
            positions.append(idx)
        if positions != sorted(positions):
            print(f"FAIL quad emit={emit} wrong priority order: {positions}", file=sys.stderr)
            return 1

    # 2. Partial static satisfaction (--target-feature=+sse4.1)
    part_ax = os.path.join(tmp_dir, "partial_dot.ax")
    write_ax(part_ax, PARTIAL_STATIC_SRC)
    r_ok = run_cmd(
        [compiler, "run", "--interp", "--target-feature=+sse4.1", "--interp-cpu-features=sse4.1", "--std-root", std_root, part_ax],
        root,
    )
    if r_ok.returncode != 28:
        print(f"FAIL partial static sse4.1 interp: rc={r_ok.returncode} err={r_ok.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1
    # Under --interp-cpu-features=sse2, static --target-feature=+sse4.1 bypasses the sse4.1 guard and traps.
    r_trap = run_cmd(
        [compiler, "run", "--interp", "--target-feature=+sse4.1", "--interp-cpu-features=sse2", "--std-root", std_root, part_ax],
        root,
    )
    trap_out = (r_trap.stdout + r_trap.stderr).decode("utf-8", errors="replace")
    if r_trap.returncode != 125 or "AX_UNSAFE_INTERP_UB" not in trap_out:
        print(f"FAIL partial static sse2 trap: rc={r_trap.returncode} out={trap_out}", file=sys.stderr)
        return 1

    # 3. Native -O1 objdump verification (if objdump is on PATH)
    objdump = shutil.which("objdump")
    if objdump:
        obj_rt = os.path.join(tmp_dir, "partial_O1_rt.obj")
        obj_st = os.path.join(tmp_dir, "partial_O1_st.obj")
        rb1 = run_cmd([compiler, "build", "-O1", "--emit=obj", "--std-root", std_root, part_ax, "-o", obj_rt], root)
        rb2 = run_cmd([compiler, "build", "-O1", "--emit=obj", "--target-feature=+avx2,+fma", "--std-root", std_root, part_ax, "-o", obj_st], root)
        if rb1.returncode != 0 or rb2.returncode != 0:
            print(f"FAIL obj build: rt={rb1.returncode} st={rb2.returncode}", file=sys.stderr)
            return 1

        d_rt = run_cmd([objdump, "-dr", obj_rt], root).stdout.decode("utf-8", errors="replace")
        blocks_rt = {}
        for blk in re.split(r"\n(?=[0-9a-f]+ <[^>]+>:)", d_rt):
            m = re.match(r"[0-9a-f]+ <([^>]+)>:", blk)
            if m:
                blocks_rt[m.group(1)] = blk

        for sym in ("partial_dot", "partial_dot$mv$avx2_fma", "partial_dot$mv$sse4_1", "partial_dot$mv$default"):
            if sym not in blocks_rt:
                print(f"FAIL objdump rt missing symbol {sym}", file=sys.stderr)
                return 1
        if "ymm" not in blocks_rt["partial_dot$mv$avx2_fma"] or "vzeroupper" not in blocks_rt["partial_dot$mv$avx2_fma"]:
            print("FAIL objdump rt: avx2_fma clone missing ymm/vzeroupper", file=sys.stderr)
            return 1
        for safe_sym in ("partial_dot", "partial_dot$mv$sse4_1", "partial_dot$mv$default"):
            if "ymm" in blocks_rt[safe_sym] or "vzeroupper" in blocks_rt[safe_sym]:
                print(f"FAIL objdump rt: {safe_sym} leaked ymm/vzeroupper!", file=sys.stderr)
                return 1
        disp_rt = blocks_rt["partial_dot"]
        for want_rel in ("detected_feature_mask", "partial_dot$mv$avx2_fma", "partial_dot$mv$sse4_1", "partial_dot$mv$default"):
            if want_rel not in disp_rt:
                print(f"FAIL objdump rt: dispatcher missing relocation {want_rel}", file=sys.stderr)
                return 1

        d_st = run_cmd([objdump, "-dr", obj_st], root).stdout.decode("utf-8", errors="replace")
        blocks_st = {}
        for blk in re.split(r"\n(?=[0-9a-f]+ <[^>]+>:)", d_st):
            m = re.match(r"[0-9a-f]+ <([^>]+)>:", blk)
            if m:
                blocks_st[m.group(1)] = blk
        if "partial_dot" not in blocks_st:
            print("FAIL objdump st missing partial_dot", file=sys.stderr)
            return 1
        disp_st = blocks_st["partial_dot"]
        if "detected_feature_mask" in disp_st or "partial_dot$mv$default" in disp_st:
            print(f"FAIL objdump st: static dispatcher still references runtime detect/default", file=sys.stderr)
            return 1
        if "partial_dot$mv$avx2_fma" not in disp_st:
            print("FAIL objdump st: static dispatcher missing direct call to avx2_fma clone", file=sys.stderr)
            return 1

    # 4. Additional negative attribute validation cases (AXS-CPU-030)
    neg_cases = [
        ("dup_implied_dag", '@multiversion("avx2,sse4.1", "avx2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("baseline_only", '@multiversion("sse2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("negated_feat", '@multiversion("-avx2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_UNKNOWN_FEATURE"),
        ("dup_attr", '@multiversion("avx2")\n@multiversion("sse4.1")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("non_str_arg", '@multiversion(123)\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("dup_default", '@multiversion("avx2", "default", "default")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("intrinsic_fn", '@intrinsic\n@multiversion("avx2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { 0 }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
    ]
    for name, src, code in neg_cases:
        if not check_diag(compiler, std_root, tmp_dir, root, name, src, code):
            return 1

    print("T478-MV-ADVERSARIAL-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
