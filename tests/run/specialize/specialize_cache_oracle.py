#!/usr/bin/env python3
"""
T553 (SPEC-60 AXS-CTM-020/021/022): live engine probe for `compiler.types.specialize` (canonical specialisation
keys, deduplication, budgets, deterministic names) and `compiler.driver.ctm_cache` (structural MIR digest, SPEC-60
cache key with every semantic input, order-independent dependency digest, lifted-value codec, the cache itself with
equivalence to a fresh evaluation, invalidation on an input change, corruption rejection).

The probe `specialize_cache_probe.ax.in` is linked with the real `compiler/` modules (their transitive closure is
resolved by `bundle_common.assemble_template_bundle`), built with the compiler under test at -O0 and -O1, run, and its
stdout compared with the expected list. Both optimisation levels must give the same output.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PROBE_TEMPLATE = HERE / "specialize_cache_probe.ax.in"

EXPECTED_STDOUT = (
    "PROBE_SPEC_KEYS=OK\n"
    "PROBE_SPEC_TABLE_BUDGET=OK\n"
    "PROBE_CTM_MIR_HASH=OK\n"
    "PROBE_CTM_KEY_INPUTS=OK\n"
    "PROBE_CTM_DEP_SET=OK\n"
    "PROBE_CTM_VALUE_CODEC=OK\n"
    "PROBE_CTM_CACHE_EQUIV_AND_INVALIDATION=OK\n"
    "PROBE_SPECIALIZE_CACHE_ALL=PASS\n"
)

BODY = (
    "mir_body {\n"
    "    let mut _0: type#8;\n"
    "    let _1: type#8;\n"
    "    bb0: {\n"
    "        _0 = copy _1 %s const %d;\n"
    "        return;\n"
    "    }\n"
    "}\n"
)

BLOBS: list[bytes] = [
    (BODY % ("+", 3)).encode(),
    # same body, other layout
    (
        "mir_body {\n\n"
        "      let mut _0: type#8;\n"
        "  let _1: type#8;\n\n"
        "  bb0: {\n"
        "           _0 = copy _1 + const 3;\n"
        "      return;\n"
        "  }\n"
        "}\n"
    ).encode(),
    (BODY % ("+", 4)).encode(),
    (BODY % ("-", 3)).encode(),
    b"dep_a",
    b"dep_b!",
]


def run_cmd(args: list[str], cwd: str | None = None, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
    )


def get_axiomc(compiler: str, build_dir: str) -> str:
    base = os.path.basename(compiler).lower()
    if base.startswith("axiomc"):
        return compiler
    for cand in ("axiomc2.exe", "axiomc1.exe", "axiomc.exe", "axiomc2", "axiomc1", "axiomc"):
        p = os.path.join(build_dir, cand)
        if os.path.isfile(p):
            return p
    return compiler


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: specialize_cache_oracle.py <compiler> <build> <tmp> <root>\n")
        return 2
    compiler = os.path.abspath(sys.argv[1])
    build_dir = os.path.abspath(sys.argv[2])
    tmp_dir = pathlib.Path(sys.argv[3]).resolve()
    root = os.path.abspath(sys.argv[4])
    tmp_dir.mkdir(parents=True, exist_ok=True)
    axiomc = get_axiomc(compiler, build_dir)
    exe_ext = ".exe" if os.name == "nt" else ""

    selfhost_dir = os.path.join(root, "tests", "selfhost")
    selfhost_opt_dir = os.path.join(selfhost_dir, "opt")
    for d in (selfhost_dir, selfhost_opt_dir):
        if d not in sys.path:
            sys.path.insert(0, d)
    import bundle_common as bc  # noqa: E402
    import gen_opt_tests as got  # noqa: E402

    template_text = PROBE_TEMPLATE.read_text(encoding="utf-8").replace(
        "@PROBE_MIR_FN@", got.str_fn("probe_mir_raw", BLOBS)
    )
    template_path = tmp_dir / "specialize_cache_probe.template.ax.in"
    template_path.write_text(template_text, encoding="utf-8", newline="\n")
    seeds = [
        "compiler.types.specialize",
        "compiler.driver.ctm_cache",
        "compiler.mir.mir",
        "compiler.types.types",
        "compiler.diag.format",
    ]
    bundle_text = bc.assemble_template_bundle(str(template_path), seeds, include_std_sys=False, root=root)
    bundle = tmp_dir / "specialize_cache_probe_bundle.ax"
    bundle.write_text(bundle_text, encoding="utf-8", newline="\n")

    for flag in ("-O0", "-O1"):
        exe = tmp_dir / f"specialize_cache_probe_{flag[1:]}{exe_ext}"
        b = run_cmd(
            [axiomc, "build", "--stack-reserve=67108864", flag, "-o", str(exe), str(bundle)], root, timeout=1500
        )
        if b.returncode != 0:
            sys.stderr.write(f"build specialize_cache_probe {flag} failed:\n{b.stdout}\n{b.stderr}\n")
            return 1
        r = run_cmd([str(exe)], root, timeout=180)
        out = r.stdout.replace("\r\n", "\n")
        if r.returncode != 0:
            sys.stderr.write(
                f"specialize_cache_probe {flag} failed with exit code {r.returncode}:\n{r.stderr}\nstdout:\n{out}\n"
            )
            return 1
        if out != EXPECTED_STDOUT:
            sys.stderr.write(f"stdout mismatch under {flag}:\nexpected:\n{EXPECTED_STDOUT}\ngot:\n{out}\n")
            return 1

    sys.stdout.buffer.write(b"SPECIALIZE-CACHE-ENGINE-OK\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
