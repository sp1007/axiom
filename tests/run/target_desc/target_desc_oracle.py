#!/usr/bin/env python3
"""Oracle for E16.1 TargetDesc registry / RegisterFile / CallConvDesc (T654).

Assembles the real compiler modules `compiler.target.desc` and
`compiler.abi.table` (plus kernel dependencies) with
`target_desc_probe.ax.in`, then executes the bundled probe under `--interp`,
`-O0 --verify-each` and `-O1 --verify-each` for byte-identical parity.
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
    ("compiler.abi.table", "compiler"),
]

EXPECTED_STDOUT = (
    "probe[registry] ok\n"
    "probe[validate] ok\n"
    "probe[regfile] ok\n"
    "probe[features] ok\n"
    "probe[fingerprint] ok\n"
    "probe[abi-rows] ok\n"
    "probe[abi] ok\n"
    "TARGET-DESC-PROBE-PASS\n"
)


def run_cmd(cmd, cwd):
    return subprocess.run(
        cmd, cwd=str(cwd), text=True, encoding="utf-8",
        errors="replace", capture_output=True, check=False,
    )


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: target_desc_oracle.py <axiomc> [build] [tmp] [root]", file=sys.stderr)
        return 2
    axiomc = pathlib.Path(sys.argv[1]).resolve()
    case_dir = pathlib.Path(__file__).resolve().parent
    if not axiomc.is_file():
        print(f"missing compiler binary: {axiomc}", file=sys.stderr)
        return 2

    errors = []
    # T654a: every `expect <check-name>` row in the stored clang oracle
    # must be a check the probe actually runs.
    oracle_text = (case_dir / "abi_clang_oracle.txt").read_text(encoding="utf-8")
    probe_src = (case_dir / "target_desc_probe.ax.in").read_text(encoding="utf-8")
    for line in oracle_text.splitlines():
        if line.startswith("expect "):
            name = line.split()[1]
            if f'"{name}"' not in probe_src:
                errors.append(f"[clang-oracle] check {name} not in probe")
    with tempfile.TemporaryDirectory(prefix="axiom_target_desc_") as td:
        tmp_path = pathlib.Path(td)
        bundle_path = tmp_path / "target_desc_probe_bundle.ax"
        host_target = "x86_64-linux" if sys.platform.startswith("linux") else "x86_64-windows"
        prelude = bc.build_prelude_text(include_sym_pad=True, include_std_sys=True, root=str(ROOT), target=host_target)
        modules_text = bc.assemble_compiler_modules(BUNDLE_MODULES, root=str(ROOT))
        probe_text = (case_dir / "target_desc_probe.ax.in").read_text(encoding="utf-8")
        bundle_path.write_text(
            prelude + "\n" + modules_text + "\n// ---probe: target_desc_probe.ax.in---\n\n" + probe_text,
            encoding="utf-8",
        )

        r = run_cmd([str(axiomc), "run", "--interp", "--std-root", str(ROOT / "std"), str(bundle_path)], tmp_path)
        if r.returncode != 0 or r.stdout.replace("\r\n", "\n") != EXPECTED_STDOUT:
            errors.append(f"[interp] rc={r.returncode} stdout={r.stdout!r} stderr={r.stderr}")
        else:
            for label, flags in [("O0", ["-O0", "--verify-each"]), ("O1", ["-O1", "--verify-each"])]:
                exe_path = tmp_path / f"target_desc_probe_{label}"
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
    sys.stdout.buffer.write(b"TARGET-DESC-ENGINE-OK\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
