#!/usr/bin/env python3
"""T549 regression: `optir_verify_contract` rejects an oversized `pred_count` / `succ_count` without reading memory.

Assembles `optir_verify_bounds_probe.ax.in` with the current `compiler/` sources into a bundle and runs it
  * under `--interp` (the UB-04 detector is always on: an out-of-range or uninitialised `preds[]` read aborts with
    AX_UNSAFE_INTERP_UB, so a pass proves the verifier never indexed the corrupt list), and
  * natively at -O0 and -O1 (exact stdout and exit code are compared).
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
EXPECTED_PROBE_STDOUT = "PROBE_VERIFY_BOUNDS=OK\n"


def run_cmd(args, cwd=None, timeout=600):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def get_axiomc(compiler: str, build_dir: str) -> str:
    if os.path.basename(compiler).lower().startswith("axiomc"):
        return compiler
    for cand in ("axiomc2.exe", "axiomc1.exe", "axiomc.exe", "axiomc2", "axiomc1", "axiomc"):
        p = os.path.join(build_dir, cand)
        if os.path.isfile(p):
            return p
    return compiler


def assemble_probe(root: str) -> str:
    selfhost_dir = os.path.join(root, "tests", "selfhost")
    selfhost_opt_dir = os.path.join(selfhost_dir, "opt")
    for d in (selfhost_dir, selfhost_opt_dir):
        if d not in sys.path:
            sys.path.insert(0, d)

    import bundle_common as bc  # noqa: E402
    import gen_opt_tests as got  # noqa: E402

    template = (HERE / "optir_verify_bounds_probe.ax.in").read_text(encoding="utf-8")
    main_src = template.replace("@PROBE_MIR_FN@", got.str_fn("probe_mir_raw", [got.UNIT_MIR_SNIPPETS[17]]))
    prelude = bc.build_prelude_text(include_sym_pad=True, include_std_sys=False, root=root)
    modules_src = bc.assemble_compiler_modules(got.CORE_MODULES, root=root)
    return prelude + "\n" + modules_src + "\n" + main_src


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: optir_verify_bounds_oracle.py <compiler> <build> <tmp> <root>\n")
        return 2
    compiler, build_dir, tmp_str, root = sys.argv[1:5]
    axiomc = os.path.abspath(get_axiomc(compiler, build_dir))
    tmp_dir = pathlib.Path(os.path.abspath(tmp_str))
    tmp_dir.mkdir(parents=True, exist_ok=True)
    root = os.path.abspath(root)
    exe_ext = ".exe" if os.name == "nt" else ""

    bundle = tmp_dir / "optir_verify_bounds_bundle.ax"
    bundle.write_text(assemble_probe(root), encoding="utf-8", newline="\n")

    ip = run_cmd([axiomc, "run", "--interp", str(bundle)], root, timeout=900)
    out = ip.stdout.replace("\r\n", "\n")
    if "AX_UNSAFE_INTERP_UB" in ip.stderr or "AX_UNSAFE_INTERP_UB" in out:
        sys.stderr.write(f"interp: UB detected (verifier read a corrupt list):\n{ip.stderr[-3000:]}\n")
        return 1
    if ip.returncode != 0 or out != EXPECTED_PROBE_STDOUT:
        sys.stderr.write(f"interp failed rc={ip.returncode}\nexpected:\n{EXPECTED_PROBE_STDOUT}\ngot:\n{out}\n{ip.stderr[-3000:]}\n")
        return 1

    for flag in ("-O0", "-O1"):
        exe = tmp_dir / f"optir_verify_bounds{flag[1:]}{exe_ext}"
        bp = run_cmd([axiomc, "build", "--stack-reserve=67108864", flag, "-o", str(exe), str(bundle)], root, timeout=900)
        if bp.returncode != 0:
            sys.stderr.write(f"build {flag} failed:\n{bp.stderr[-3000:]}\n")
            return 1
        rp = run_cmd([str(exe)], root, timeout=300)
        nout = rp.stdout.replace("\r\n", "\n")
        if rp.returncode != 0 or nout != EXPECTED_PROBE_STDOUT:
            sys.stderr.write(f"native {flag} rc={rp.returncode}\nexpected:\n{EXPECTED_PROBE_STDOUT}\ngot:\n{nout}\n{rp.stderr[-2000:]}\n")
            return 1

    sys.stdout.buffer.write(b"OPTIR-VERIFY-BOUNDS-OK\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
