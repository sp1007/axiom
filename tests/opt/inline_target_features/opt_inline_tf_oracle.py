#!/usr/bin/env python3
"""Oracle test for T472c (SPEC-44 AXS-CPU-013, SPEC-73 AXS-INL-020/021/035):
Inliner target-feature subset legality at -O1.

Assembles `compiler.opt.inline` + `compiler.mir.builder` + dependencies with
`opt_inline_tf_probe.ax.in`, compiles it with `axiomc`, and executes it to verify:
  1. Baseline caller -> `@target_feature("fma")` callee (and `@inline(always)` variant) is
     INLINE_ILLEGAL(INLINE_REASON_TARGET_FEATURE_SUBSET = 11) and retains its MIR_TERM_CALL.
  2. Baseline caller -> `@target_feature("avx2") @inline(always)` callee is blocked with reason 11.
  3. `@target_feature("avx2")` caller -> `@target_feature("fma")` callee (non-subset) is blocked.
  4. `@target_feature("fma")` caller -> baseline callee (narrower into wider) IS inlined.
  5. `@target_feature("fma")` caller -> `@target_feature("fma")` callee (identical) IS inlined.
  6. `@target_feature("avx2,fma")` caller -> `@target_feature("fma")` callee (superset) IS inlined.
  7. Impl method with `@target_feature("fma")` resolved via `callgraph_set_hir_context` when
     `fn_item == null` is blocked from inlining into a baseline caller.
  8. When `Thir.session_target_features` enables `fma`, baseline caller -> `fma` callee becomes legal.
  9. `inline_print` inspection trace records `legality=ILLEGAL reason=11` deterministically.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PROBE_TEMPLATE = HERE / "opt_inline_tf_probe.ax.in"

EXPECTED_PROBE_STDOUT = (
    "PROBE_INLINE_TF_BLOCK_FMA=OK\n"
    "PROBE_INLINE_TF_BLOCK_AVX2=OK\n"
    "PROBE_INLINE_TF_BLOCK_DISJOINT=OK\n"
    "PROBE_INLINE_TF_ALLOW_NARROW_AND_SAME=OK\n"
    "PROBE_INLINE_TF_IMPL_AND_SESSION=OK\n"
    "PROBE_INLINE_TF_TRACE=OK\n"
    "PROBE_INLINE_TF_ALL=OK\n"
)

PROBE_BLOBS: list[bytes] = [
    # Blob 0: virtual file path
    b"probe_inline_tf_src.ax",
    # Blob 1: Axiom source covering all target-feature inlining shapes
    (
        b"@target_feature(\"fma\")\n"
        b"fn fma_callee(x: i32) -> i32 {\n"
        b"    x + 1\n"
        b"}\n"
        b"\n"
        b"@target_feature(\"fma\")\n"
        b"@inline(always)\n"
        b"fn fma_always_callee(x: i32) -> i32 {\n"
        b"    x + 2\n"
        b"}\n"
        b"\n"
        b"@target_feature(\"avx2\")\n"
        b"@inline(always)\n"
        b"fn avx2_always_callee(x: i32) -> i32 {\n"
        b"    x + 3\n"
        b"}\n"
        b"\n"
        b"fn base_helper(x: i32) -> i32 {\n"
        b"    x + 4\n"
        b"}\n"
        b"\n"
        b"fn base_calls_fma(x: i32) -> i32 {\n"
        b"    unsafe { fma_callee(x) }\n"
        b"}\n"
        b"\n"
        b"fn base_calls_fma_always(x: i32) -> i32 {\n"
        b"    unsafe { fma_always_callee(x) }\n"
        b"}\n"
        b"\n"
        b"fn base_calls_avx2_always(x: i32) -> i32 {\n"
        b"    unsafe { avx2_always_callee(x) }\n"
        b"}\n"
        b"\n"
        b"@target_feature(\"avx2\")\n"
        b"fn avx2_calls_fma(x: i32) -> i32 {\n"
        b"    unsafe { fma_callee(x) }\n"
        b"}\n"
        b"\n"
        b"@target_feature(\"fma\")\n"
        b"fn fma_calls_base(x: i32) -> i32 {\n"
        b"    base_helper(x)\n"
        b"}\n"
        b"\n"
        b"@target_feature(\"fma\")\n"
        b"fn fma_calls_fma(x: i32) -> i32 {\n"
        b"    fma_callee(x)\n"
        b"}\n"
        b"\n"
        b"@target_feature(\"avx2,fma\")\n"
        b"fn avx2_fma_calls_fma(x: i32) -> i32 {\n"
        b"    fma_callee(x)\n"
        b"}\n"
        b"\n"
        b"struct ImplBox {\n"
        b"    v: i32,\n"
        b"}\n"
        b"\n"
        b"impl ImplBox {\n"
        b"    @target_feature(\"fma\")\n"
        b"    @inline(always)\n"
        b"    fn fma_method(x: i32) -> i32 {\n"
        b"        x + 9\n"
        b"    }\n"
        b"}\n"
        b"\n"
        b"fn base_calls_impl_fma(x: i32) -> i32 {\n"
        b"    unsafe { ImplBox.fma_method(x) }\n"
        b"}\n"
    ),
]


def run_cmd(args: list[str], cwd: str, timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def get_axiomc(compiler: str, build_dir: str, tmp_dir: str, root: str) -> str:
    exe_ext = ".exe" if os.name == "nt" else ""
    cbase = os.path.basename(compiler).lower()
    if cbase.startswith("axiomc") and os.path.isfile(compiler):
        return compiler
    for cand in (
        os.path.join(build_dir, "axiomc" + exe_ext),
        os.path.join(root, "build", "axiomc" + exe_ext),
        os.path.join(tmp_dir, "axiomc" + exe_ext),
    ):
        if os.path.isfile(cand):
            return cand
    out_bin = os.path.join(tmp_dir, "axiomc" + exe_ext)
    proc = run_cmd([sys.executable, os.path.join(root, "tools", "build_axiomc.py"), "--compiler", compiler, "-o", out_bin], root, timeout=1800)
    if proc.returncode != 0 or not os.path.isfile(out_bin):
        raise RuntimeError(f"build_axiomc.py failed:\n{proc.stdout}\n{proc.stderr}")
    return out_bin


def assemble_probe(root: str, probe_template_path: pathlib.Path) -> str:
    sys.path.insert(0, os.path.join(root, "tests", "selfhost"))
    sys.path.insert(0, os.path.join(root, "tests", "selfhost", "opt"))
    import bundle_common as bc  # type: ignore
    import gen_opt_tests as got  # type: ignore

    template_text = probe_template_path.read_text(encoding="utf-8")
    main_src = template_text.replace("@PROBE_MIR_FN@", got.str_fn("probe_mir_raw", PROBE_BLOBS))
    prelude = bc.build_prelude_text(include_sym_pad=True, include_std_sys=False, root=root)
    extra_modules = [
        ("compiler.opt.alias", "compiler"),
        ("compiler.opt.memopt", "compiler"),
        ("compiler.opt.escape", "compiler"),
        ("compiler.opt.sroa", "compiler"),
        ("compiler.opt.inline", "compiler"),
    ]
    opt_modules = list(got.PIPELINE_MODULES)
    opt_modules.extend(extra_modules)
    modules_src = bc.assemble_compiler_modules(opt_modules, root=root)
    return prelude + "\n" + modules_src + "\n" + main_src


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: opt_inline_tf_oracle.py <compiler> <build> <tmp> <root>\n")
        return 2

    compiler = os.path.abspath(sys.argv[1])
    build_dir = os.path.abspath(sys.argv[2])
    tmp_dir_str = os.path.abspath(sys.argv[3])
    root = os.path.abspath(sys.argv[4])
    axiomc = os.path.abspath(get_axiomc(compiler, build_dir, tmp_dir_str, root))
    tmp_dir = pathlib.Path(tmp_dir_str)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    exe_ext = ".exe" if os.name == "nt" else ""

    probe_template = pathlib.Path(root) / "tests" / "opt" / "inline_target_features" / "opt_inline_tf_probe.ax.in"
    if not probe_template.is_file():
        probe_template = PROBE_TEMPLATE
    probe_bundle = tmp_dir / "opt_inline_tf_probe_bundle.ax"
    probe_bundle.write_text(assemble_probe(root, probe_template), encoding="utf-8", newline="\n")

    probe_exe = tmp_dir / f"opt_inline_tf_probe{exe_ext}"
    bproc = run_cmd(
        [axiomc, "build", "--stack-reserve=67108864", "-O0", "-o", str(probe_exe), str(probe_bundle)],
        root,
        timeout=1500,
    )
    if bproc.returncode != 0:
        sys.stderr.write(f"build opt_inline_tf_probe failed:\n{bproc.stdout}\n{bproc.stderr}\n")
        return 1

    rproc = run_cmd([str(probe_exe)], root, timeout=180)
    if rproc.returncode != 0:
        sys.stderr.write(
            f"opt_inline_tf_probe failed with exit code {rproc.returncode}:\n{rproc.stderr}\nstdout:\n{rproc.stdout}\n"
        )
        return 1

    norm_out = rproc.stdout.replace("\r\n", "\n")
    if norm_out != EXPECTED_PROBE_STDOUT:
        sys.stderr.write(
            f"stdout mismatch:\nexpected:\n{EXPECTED_PROBE_STDOUT}\ngot:\n{norm_out}\n"
        )
        return 1

    sys.stdout.buffer.write(b"OPT-INLINE-TARGET-FEATURES-OK\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
