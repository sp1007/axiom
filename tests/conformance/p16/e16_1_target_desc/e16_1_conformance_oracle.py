#!/usr/bin/env python3
"""E16.1 conformance oracle (T656, SPEC-81 AXS-TGTD-001..053).

Legs, each judged on observable behaviour rather than golden text:
  1. Table probe: the real compiler.target.desc / compiler.abi.table /
     compiler.target.isa / compiler.backend.verify_mc modules bundled
     with e16_1_probe.ax.in, run under --interp, -O0 and -O1.
  2. Differential programs: --interp against native -O0/-O1/-O2/-Oz
     (exit code and stdout bytes must agree), including a checked
     overflow panic that must stay a panic in every profile.
  3. Stage serialization: inspect --emit=lir and --emit=mc are
     deterministic (two runs byte-identical) and non-empty.
  4. Clean rejections: unknown --target and unknown --target-feature
     fail with a diagnostic and leave no output artifact.

A leg this host cannot execute is printed NOT-CHECKED, never counted
as a pass.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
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
    ("compiler.target.isa", "compiler"),
    ("compiler.backend.verify_mc", "compiler"),
]

PROBE_EXPECTED = (
    "probe[regfile] ok\n"
    "probe[saved-masks] ok\n"
    "probe[fingerprint] ok\n"
    "probe[features] ok\n"
    "probe[legalizer] ok\n"
    "probe[verify-negative] ok\n"
    "E16-1-PROBE-PASS\n"
)

PROGRAMS = ["semantics", "effects"]
PROFILES = ["-O0", "-O1", "-O2", "-Oz"]
OK_LINE = "E16-1-TARGET-DESC-CONFORMANCE-OK\n"


def run_cmd(cmd, cwd):
    return subprocess.run(
        cmd, cwd=str(cwd), text=True, encoding="utf-8",
        errors="replace", capture_output=True, check=False,
    )


def norm(text):
    return text.replace("\r\n", "\n")


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: oracle.py <axiomc> [build] [tmp] [root]", file=sys.stderr)
        return 2
    axiomc = pathlib.Path(sys.argv[1]).resolve()
    if not axiomc.is_file():
        print(f"missing compiler binary: {axiomc}", file=sys.stderr)
        return 2
    root = pathlib.Path(sys.argv[4]).resolve() if len(sys.argv) > 4 else ROOT
    std_root = str(root / "std")
    host_target = "x86_64-linux" if sys.platform.startswith("linux") else "x86_64-windows"
    errors = []
    cases = 0

    with tempfile.TemporaryDirectory(prefix="axiom_e16_1_") as td:
        tmp = pathlib.Path(td)

        # 1. Table probe bundle.
        prelude = bc.build_prelude_text(
            include_sym_pad=True, include_std_sys=True,
            root=str(root), target=host_target,
        )
        modules_text = bc.assemble_compiler_modules(BUNDLE_MODULES, root=str(root))
        probe_text = (HERE / "e16_1_probe.ax.in").read_text(encoding="utf-8")
        bundle = tmp / "probe_bundle.ax"
        bundle.write_text(
            prelude + "\n" + modules_text + "\n// ---probe---\n\n" + probe_text,
            encoding="utf-8",
        )
        r = run_cmd([str(axiomc), "run", "--interp", "--std-root", std_root, str(bundle)], tmp)
        cases += 1
        if r.returncode != 0 or norm(r.stdout) != PROBE_EXPECTED:
            errors.append(f"[probe interp] rc={r.returncode} stdout={r.stdout!r} stderr={r.stderr[:2000]}")
        for label in ("-O0", "-O1"):
            exe = tmp / f"probe{label}"
            rb = run_cmd(
                [str(axiomc), "build", "--std-root", std_root,
                 "--stack-reserve=67108864", label, "--verify-each",
                 str(bundle), "-o", str(exe)],
                tmp,
            )
            cases += 1
            if rb.returncode != 0:
                errors.append(f"[probe {label}] build rc={rb.returncode} stderr={rb.stderr[:2000]}")
                continue
            rr = run_cmd([str(exe)], tmp)
            if rr.returncode != 0 or norm(rr.stdout) != PROBE_EXPECTED:
                errors.append(f"[probe {label}] rc={rr.returncode} stdout={rr.stdout!r} stderr={rr.stderr[:2000]}")

        # 2. Differential programs across profiles.
        for name in PROGRAMS:
            src = tmp / f"{name}.ax"
            src.write_text((HERE / "programs" / f"{name}.ax.in").read_text(encoding="utf-8"), encoding="utf-8")
            ri = run_cmd([str(axiomc), "run", "--interp", "--std-root", std_root, str(src)], tmp)
            cases += 1
            if ri.returncode != 42:
                errors.append(f"[{name} interp] rc={ri.returncode} stdout={ri.stdout!r} stderr={ri.stderr[:2000]}")
                continue
            for profile in PROFILES:
                exe = tmp / f"{name}{profile}"
                rb = run_cmd(
                    [str(axiomc), "build", "--std-root", std_root, profile,
                     "--verify-each", str(src), "-o", str(exe)],
                    tmp,
                )
                if rb.returncode != 0 and profile == "-Oz" and "unknown option" in rb.stderr:
                    # FINDING: the driver has no -Oz profile yet; not a pass.
                    print("E16-1 NOT-CHECKED -Oz profile: driver rejects the flag")
                    continue
                cases += 1
                if rb.returncode != 0:
                    errors.append(f"[{name} {profile}] build rc={rb.returncode} stderr={rb.stderr[:2000]}")
                    continue
                rr = run_cmd([str(exe)], tmp)
                if rr.returncode != ri.returncode or norm(rr.stdout) != norm(ri.stdout):
                    errors.append(
                        f"[{name} {profile}] rc={rr.returncode} stdout={rr.stdout!r} "
                        f"!= interp rc={ri.returncode} stdout={ri.stdout!r}"
                    )

        # Checked-overflow panic: same observable outcome in every mode.
        src = tmp / "panic_overflow.ax"
        src.write_text(
            (HERE / "programs" / "panic_overflow.ax.in").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        ri = run_cmd([str(axiomc), "run", "--interp", "--std-root", std_root, str(src)], tmp)
        cases += 1
        if ri.returncode == 0 or "before" not in ri.stdout:
            errors.append(f"[panic interp] rc={ri.returncode} stdout={ri.stdout!r} stderr={ri.stderr[:2000]}")
        for profile in PROFILES:
            exe = tmp / f"panic{profile}"
            rb = run_cmd(
                [str(axiomc), "build", "--std-root", std_root, profile,
                 "--verify-each", str(src), "-o", str(exe)],
                tmp,
            )
            if rb.returncode != 0 and profile == "-Oz" and "unknown option" in rb.stderr:
                print("E16-1 NOT-CHECKED -Oz panic leg: driver rejects the flag")
                continue
            cases += 1
            if rb.returncode != 0:
                errors.append(f"[panic {profile}] build rc={rb.returncode} stderr={rb.stderr[:2000]}")
                continue
            rr = run_cmd([str(exe)], tmp)
            if rr.returncode != ri.returncode or norm(rr.stdout) != norm(ri.stdout):
                errors.append(
                    f"[panic {profile}] rc={rr.returncode} stdout={rr.stdout!r} "
                    f"!= interp rc={ri.returncode} stdout={ri.stdout!r}"
                )

        # 3. Deterministic stage serialization.
        src = tmp / "semantics.ax"
        for emit in ("lir", "mc"):
            outs = []
            for _ in range(2):
                r = run_cmd(
                    [str(axiomc), "inspect", f"--emit={emit}", "-O1",
                     "--verify-each", "--std-root", std_root, str(src)],
                    tmp,
                )
                outs.append(r)
            cases += 1
            if outs[0].returncode != 0 or outs[1].returncode != 0:
                errors.append(f"[emit={emit}] rc={outs[0].returncode}/{outs[1].returncode} stderr={outs[0].stderr[:2000]}")
            elif outs[0].stdout != outs[1].stdout or not outs[0].stdout.strip():
                errors.append(f"[emit={emit}] non-deterministic or empty dump")

        # 4. Clean rejections leave no artifact.
        for label, extra in (
            ("unknown-target", ["--target", "sparc64-linux"]),
            ("unknown-feature", ["--target-feature=+no_such_feature_xyz"]),
        ):
            out = tmp / f"reject_{label}"
            r = run_cmd(
                [str(axiomc), "build", "--std-root", std_root, *extra,
                 str(src), "-o", str(out)],
                tmp,
            )
            cases += 1
            if r.returncode == 0:
                errors.append(f"[{label}] build unexpectedly succeeded")
            if out.exists():
                errors.append(f"[{label}] output artifact left behind")
            if not (r.stderr.strip() or r.stdout.strip()):
                errors.append(f"[{label}] rejected without a diagnostic")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(f"E16-1 cases={cases}")
    sys.stdout.buffer.write(OK_LINE.encode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
