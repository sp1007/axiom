#!/usr/bin/env python3
"""Oracle for E16.3 RISC-V 64 LP64D / flagless instruction selection (T678).

Assembles the real compiler modules `compiler.target.desc`,
`compiler.target.isa`, `compiler.abi.table`, `compiler.abi.riscv64`,
`compiler.backend.verify_mc` and `compiler.target.riscv64.isel` (plus
kernel dependencies) with the probe in this directory, then executes the
bundled probe under `--interp`, `-O0 --verify-each` and
`-O1 --verify-each` for byte-identical parity.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
SELFHOST_DIR = ROOT / "tests" / "selfhost"
if str(SELFHOST_DIR) not in sys.path:
    sys.path.insert(0, str(SELFHOST_DIR))

import bundle_common as bc  # noqa: E402

BUNDLE_MODULES = [
    ("compiler.kernel.arena", "compiler"),
    ("compiler.kernel.hash", "compiler"),
    ("compiler.kernel.id", "compiler"),
    ("compiler.kernel.interner", "compiler"),
    ("compiler.target.desc", "compiler"),
    ("compiler.target.isa", "compiler"),
    ("compiler.abi.table", "compiler"),
    ("compiler.abi.riscv64", "compiler"),
    ("compiler.backend.verify_mc", "compiler"),
    ("compiler.target.riscv64.isel", "compiler"),
]

PROBE = "riscv64_isel_probe.ax.in"
EXPECTED_STDOUT = (
    "probe[lp64d] ok\n"
    "probe[rv-plans] ok\n"
    "probe[rv-frames] ok\n"
    "probe[rv-select] ok\n"
    "probe[rv-atomic] ok\n"
    "probe[rv-verify] ok\n"
    "RISCV64-ISEL-PROBE-PASS\n"
)
OK_LINE = "RISCV64-ISEL-OK\n"


def run_cmd(cmd, cwd):
    return subprocess.run(
        cmd, cwd=str(cwd), text=True, encoding="utf-8",
        errors="replace", capture_output=True, check=False,
    )


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: oracle.py <axiomc> [build] [tmp] [root]", file=sys.stderr)
        return 2
    axiomc = pathlib.Path(sys.argv[1]).resolve()
    case_dir = pathlib.Path(__file__).resolve().parent
    if not axiomc.is_file():
        print(f"missing compiler binary: {axiomc}", file=sys.stderr)
        return 2

    errors = []
    with tempfile.TemporaryDirectory(prefix="axiom_riscv64_isel_") as td:
        tmp_path = pathlib.Path(td)
        bundle_path = tmp_path / "probe_bundle.ax"
        host_target = "x86_64-linux" if sys.platform.startswith("linux") else "x86_64-windows"
        prelude = bc.build_prelude_text(include_sym_pad=True, include_std_sys=True, root=str(ROOT), target=host_target)
        modules_text = bc.assemble_compiler_modules(BUNDLE_MODULES, root=str(ROOT))
        probe_text = (case_dir / PROBE).read_text(encoding="utf-8")
        bundle_path.write_text(
            prelude + "\n" + modules_text + "\n// ---probe---\n\n" + probe_text,
            encoding="utf-8",
        )

        r = run_cmd([str(axiomc), "run", "--interp", "--std-root", str(ROOT / "std"), str(bundle_path)], tmp_path)
        if r.returncode != 0 or r.stdout.replace("\r\n", "\n") != EXPECTED_STDOUT:
            errors.append(f"[interp] rc={r.returncode} stdout={r.stdout!r} stderr={r.stderr}")
        else:
            for label, flags in [("O0", ["-O0", "--verify-each"]), ("O1", ["-O1", "--verify-each"])]:
                exe_path = tmp_path / f"probe_{label}"
                rb = run_cmd(
                    [str(axiomc), "build", "--std-root", str(ROOT / "std"), "--stack-reserve=67108864", *flags,
                     str(bundle_path), "-o", str(exe_path)],
                    tmp_path,
                )
                if rb.returncode != 0:
                    errors.append(f"[{label}] build rc={rb.returncode} stderr={rb.stderr}")
                    continue
                rr = run_cmd([str(exe_path)], tmp_path)
                if rr.returncode != 0 or rr.stdout.replace("\r\n", "\n") != EXPECTED_STDOUT:
                    errors.append(f"[{label}] rc={rr.returncode} stdout={rr.stdout!r} stderr={rr.stderr}")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(OK_LINE.encode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
