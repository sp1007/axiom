#!/usr/bin/env python3
"""Oracle test for T478: @multiversion MIR/LIR clone synthesis, per-clone target_features,
descending priority ordering, static dispatch elimination, native mc encoding, and diagnostics.
"""
import os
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


MV_SIMD_SRC = r'''use std.simd.f32x8
use std.arch.detect.detected_feature_mask

@multiversion("sse4.1", "fma,avx2")
pub fn fma_dot(a: f32x8, b: f32x8, c: f32x8) -> f32 {
    let v = a.fma(b, c)
    v.reduce_add()
}

fn main() -> i32 {
    let _ = detected_feature_mask()
    let a = f32x8.splat(1.5f32)
    let b = f32x8.splat(2.0f32)
    let c = f32x8.splat(0.5f32)
    let r = fma_dot(a, b, c)
    r as i32
}
'''


def extract_section(text, header_prefix):
    idx = text.find(header_prefix)
    if idx < 0:
        return ""
    rest = text[idx:]
    nxt = rest.find("\n// fn ", 1)
    if nxt < 0:
        nxt = rest.find("\nmir_body {", rest.find("mir_body {") + 1)
        if nxt < 0:
            nxt = rest.find("\nlir_body {", rest.find("lir_body {") + 1)
    return rest[:nxt] if nxt > 0 else rest


def check_diag(compiler, std_root, tmp_dir, root, name, src, want_code):
    p = os.path.join(tmp_dir, f"neg_{name}.ax")
    write_ax(p, src)
    r = run_cmd([compiler, "check", "--std-root", std_root, p], root)
    out = (r.stdout + r.stderr).decode("utf-8", errors="replace")
    if r.returncode == 0 or want_code not in out:
        print(f"FAIL neg_{name}: expected {want_code}, rc={r.returncode}\n{out}", file=sys.stderr)
        return False
    return True


def main():
    if len(sys.argv) < 4:
        print("usage: multiversion_mir_lir_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = sys.argv[1]
    tmp_dir = sys.argv[2]
    root = sys.argv[3]
    std_root = os.path.join(root, "std")
    os.makedirs(tmp_dir, exist_ok=True)

    mv_ax = os.path.join(tmp_dir, "mv_simd.ax")
    write_ax(mv_ax, MV_SIMD_SRC)

    # 1. Default baseline (--emit=mir): verify clone synthesis, descending priority order, and runtime dispatch
    r_mir = run_cmd([compiler, "inspect", "--emit=mir", "--std-root", std_root, mv_ax], root)
    mir_txt = r_mir.stdout.decode("utf-8", errors="replace")
    if r_mir.returncode != 0:
        print(f"FAIL emit=mir: rc={r_mir.returncode}\n{r_mir.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    hdr_disp = "// fn fma_dot [multiversion:dispatcher] target_features=sse,sse2"
    hdr_avx2 = "// fn fma_dot$mv$avx2_fma [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2,fma"
    hdr_sse41 = "// fn fma_dot$mv$sse4_1 [multiversion:clone] target_features=sse,sse2,sse3,ssse3,sse4.1"
    hdr_def = "// fn fma_dot$mv$default [multiversion:clone] target_features=sse,sse2"

    for h in (hdr_disp, hdr_avx2, hdr_sse41, hdr_def):
        if h not in mir_txt:
            print(f"FAIL emit=mir missing header: {h}\n{mir_txt[:2000]}", file=sys.stderr)
            return 1

    # Verify descending priority order: avx2_fma before sse4_1 before default
    if not (mir_txt.find(hdr_disp) < mir_txt.find(hdr_avx2) < mir_txt.find(hdr_sse41) < mir_txt.find(hdr_def)):
        print("FAIL emit=mir: clone priority ordering incorrect", file=sys.stderr)
        return 1

    disp_mir = extract_section(mir_txt, hdr_disp)
    if "switchInt(" not in disp_mir:
        print(f"FAIL emit=mir: runtime dispatcher missing switchInt\n{disp_mir}", file=sys.stderr)
        return 1

    # 2. Default baseline (--emit=lir): verify per-clone target_features in LIR
    r_lir = run_cmd([compiler, "inspect", "--emit=lir", "--std-root", std_root, mv_ax], root)
    lir_txt = r_lir.stdout.decode("utf-8", errors="replace")
    if r_lir.returncode != 0:
        print(f"FAIL emit=lir: rc={r_lir.returncode}\n{r_lir.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    for h in (hdr_disp, hdr_avx2, hdr_sse41, hdr_def):
        if h not in lir_txt:
            print(f"FAIL emit=lir missing header: {h}\n{lir_txt[:2000]}", file=sys.stderr)
            return 1

    # 3. Static dispatch elimination (--target-feature=+avx2,+fma): dispatcher must omit switchInt
    r_mir_st = run_cmd([compiler, "inspect", "--emit=mir", "--target-feature=+avx2,+fma", "--std-root", std_root, mv_ax], root)
    mir_st = r_mir_st.stdout.decode("utf-8", errors="replace")
    if r_mir_st.returncode != 0:
        print(f"FAIL emit=mir static: rc={r_mir_st.returncode}\n{r_mir_st.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1

    hdr_disp_st = "// fn fma_dot [multiversion:dispatcher] target_features=sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,avx,avx2,fma"
    if hdr_disp_st not in mir_st:
        print(f"FAIL emit=mir static missing header: {hdr_disp_st}\n{mir_st[:1500]}", file=sys.stderr)
        return 1
    disp_st = extract_section(mir_st, hdr_disp_st)
    if "switchInt(" in disp_st:
        print(f"FAIL emit=mir static: expected static dispatch elimination (no switchInt)\n{disp_st}", file=sys.stderr)
        return 1
    if "const " not in disp_st or "[return: bb1" not in disp_st:
        print(f"FAIL emit=mir static: expected direct call to top clone\n{disp_st}", file=sys.stderr)
        return 1

    # Also verify --emit=lir with --target-feature=+avx2,+fma has no branch in dispatcher
    r_lir_st = run_cmd([compiler, "inspect", "--emit=lir", "--target-feature=+avx2,+fma", "--std-root", std_root, mv_ax], root)
    lir_st = r_lir_st.stdout.decode("utf-8", errors="replace")
    if r_lir_st.returncode != 0:
        print(f"FAIL emit=lir static: rc={r_lir_st.returncode}\n{r_lir_st.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
        return 1
    disp_lir_st = extract_section(lir_st, hdr_disp_st)
    if "branch " in disp_lir_st or "switch " in disp_lir_st:
        print(f"FAIL emit=lir static: expected no runtime branch in dispatcher\n{disp_lir_st}", file=sys.stderr)
        return 1

    # 4. Native machine-code check (--emit=mc): VZEROUPPER (c5 f8 77) present for AVX2 clone
    r_mc = run_cmd([compiler, "inspect", "--emit=mc", "--std-root", std_root, mv_ax], root)
    mc_txt = r_mc.stdout.decode("utf-8", errors="replace").lower()
    if r_mc.returncode != 0 or "c5 f8 77" not in mc_txt:
        print(f"FAIL emit=mc: expected VZEROUPPER (c5 f8 77) in avx2_fma clone, rc={r_mc.returncode}", file=sys.stderr)
        return 1

    # 5. Negative attribute validation tests (SPEC-44 AXS-CPU-030)
    neg_cases = [
        ("non_fn_struct", '@multiversion("avx2")\nstruct S { x: i32 }\nfn main() -> i32 { 0 }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("empty_args", '@multiversion()\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("dup_mask", '@multiversion("avx2,fma", "fma,avx2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("with_target_feature", '@target_feature("avx2")\n@multiversion("avx2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { 0 }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("unknown_feat", '@multiversion("avx999")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_UNKNOWN_FEATURE"),
        ("default_not_last", '@multiversion("default", "avx2")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("default_only", '@multiversion("default")\nfn f(x: i32) -> i32 { x }\nfn main() -> i32 { f(1) }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
        ("extern_fn", 'extern "C" {\n    @multiversion("avx2")\n    fn ext_f(x: i32) -> i32\n}\nfn main() -> i32 { 0 }\n', "AX_TARGET_INVALID_ATTRIBUTE"),
    ]
    for name, src, code in neg_cases:
        if not check_diag(compiler, std_root, tmp_dir, root, name, src, code):
            return 1

    print("T478-MV-MIR-LIR-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
