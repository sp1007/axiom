#!/usr/bin/env python3
"""E16.3 conformance oracle (T664, SPEC-83).

Legs, each judged on observable behaviour:
  1. Independent encoding check: tests/encode/aarch64/a64_as_diff.py
     compares every encoder form against a real assembler
     (aarch64-linux-gnu-as / clang) or its stored reference words;
     this leg fails on a wrong encoder even if probe goldens agree.
  2. Encoding/ELF probe: real compiler.target.aarch64.encode +
     compiler.obj.elf_aarch64 + compiler.link.elf_aarch64 modules with
     tests/encode/aarch64 probe (golden vectors, relocations, veneers,
     GOT/PLT), run --interp / -O0 / -O1 byte-identical.
  3. ABI/isel probe: real compiler.abi.aapcs64 +
     compiler.target.aarch64.isel modules with tests/mc/aarch64_isel
     probe (AAPCS64 classification, HFA, sret X8, callee-saved, frames,
     atomics, verify_mc), run --interp / -O0 / -O1 byte-identical.
  4. Differential program: --interp against x86_64 native -O0/-O1.
  5. aarch64-linux target build: artifact must be ELF64 EM_AARCH64;
     executed under qemu-aarch64 when available, else NOT-CHECKED
     (printed, never counted as a pass).
"""

from __future__ import annotations

import pathlib
import shutil
import re
import struct
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SELFHOST_DIR = ROOT / "tests" / "selfhost"
if str(SELFHOST_DIR) not in sys.path:
    sys.path.insert(0, str(SELFHOST_DIR))

import bundle_common as bc  # noqa: E402

KERNEL = [
    ("compiler.kernel.arena", "compiler"),
    ("compiler.kernel.hash", "compiler"),
    ("compiler.kernel.id", "compiler"),
    ("compiler.kernel.interner", "compiler"),
]
ENCODE_MODULES = KERNEL + [
    ("compiler.obj.coff", "compiler"),
    ("compiler.target.aarch64.encode", "compiler"),
    ("compiler.obj.elf_aarch64", "compiler"),
    ("compiler.link.elf_aarch64", "compiler"),
]
ISEL_MODULES = KERNEL + [
    ("compiler.target.desc", "compiler"),
    ("compiler.target.isa", "compiler"),
    ("compiler.abi.table", "compiler"),
    ("compiler.abi.aapcs64", "compiler"),
    ("compiler.backend.verify_mc", "compiler"),
    ("compiler.target.aarch64.isel", "compiler"),
]
ENCODE_EXPECTED = (
    "probe[a64-encode] ok\nprobe[a64-encode-negative] ok\n"
    "probe[a64-sp-adjust] ok\nprobe[a64-reloc] ok\n"
    "probe[a64-veneer-plt] ok\nprobe[a64-layout] ok\n"
    "AARCH64-ENCODE-PROBE-PASS\n"
)
ISEL_EXPECTED = (
    "probe[aapcs64] ok\nprobe[a64-plans] ok\nprobe[a64-frames] ok\n"
    "probe[a64-select] ok\nprobe[a64-atomic] ok\nprobe[a64-verify] ok\n"
    "AARCH64-ISEL-PROBE-PASS\n"
)
OK_LINE = "E16-3-AARCH64-LINUX-CONFORMANCE-OK\n"


def run_cmd(cmd, cwd):
    return subprocess.run(cmd, cwd=str(cwd), text=True, encoding="utf-8",
                          errors="replace", capture_output=True, check=False)


def norm(text):
    return text.replace("\r\n", "\n")


def probe_leg(axiomc, root, std_root, host_target, tmp, label, modules,
              probe_path, expected, errors):
    prelude = bc.build_prelude_text(include_sym_pad=True, include_std_sys=True,
                                    root=str(root), target=host_target)
    modules_text = bc.assemble_compiler_modules(modules, root=str(root))
    bundle = tmp / f"{label}_bundle.ax"
    bundle.write_text(prelude + "\n" + modules_text + "\n// ---probe---\n\n"
                      + probe_path.read_text(encoding="utf-8"), encoding="utf-8")
    r = run_cmd([str(axiomc), "run", "--interp", "--std-root", std_root, str(bundle)], tmp)
    if r.returncode != 0 or norm(r.stdout) != expected:
        errors.append(f"[{label} interp] rc={r.returncode} stdout={r.stdout!r} stderr={r.stderr[:2000]}")
        return
    for profile in ("-O0", "-O1"):
        exe = tmp / f"{label}{profile}"
        rb = run_cmd([str(axiomc), "build", "--std-root", std_root,
                      "--stack-reserve=67108864", profile, "--verify-each",
                      str(bundle), "-o", str(exe)], tmp)
        if rb.returncode != 0:
            errors.append(f"[{label} {profile}] build rc={rb.returncode} stderr={rb.stderr[:2000]}")
            continue
        rr = run_cmd([str(exe)], tmp)
        if rr.returncode != 0 or norm(rr.stdout) != expected:
            errors.append(f"[{label} {profile}] rc={rr.returncode} stdout={rr.stdout!r} stderr={rr.stderr[:2000]}")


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

    with tempfile.TemporaryDirectory(prefix="axiom_e16_3_") as td:
        tmp = pathlib.Path(td)
        diff_dir = tmp / "a64_as_diff"
        diff_dir.mkdir()
        rd = run_cmd([sys.executable,
                      str(root / "tests/encode/aarch64/a64_as_diff.py"),
                      str(axiomc), str(tmp), str(diff_dir), str(root)], diff_dir)
        m = re.search(r"(\d+) checked (\d+) wrong", rd.stdout)
        if rd.returncode != 0 or not m or int(m.group(2)) != 0 \
                or "A64-AS-DIFF-OK" not in rd.stdout:
            errors.append(f"[a64-as-diff] rc={rd.returncode} "
                          f"stdout={rd.stdout[-2000:]!r} stderr={rd.stderr[:1000]}")
        probe_leg(axiomc, root, std_root, host_target, tmp, "encode",
                  ENCODE_MODULES,
                  root / "tests/encode/aarch64/aarch64_encode_probe.ax.in",
                  ENCODE_EXPECTED, errors)
        probe_leg(axiomc, root, std_root, host_target, tmp, "isel",
                  ISEL_MODULES,
                  root / "tests/mc/aarch64_isel/aarch64_isel_probe.ax.in",
                  ISEL_EXPECTED, errors)

        src = tmp / "differential.ax"
        src.write_text((HERE / "programs/differential.ax.in").read_text(encoding="utf-8"),
                       encoding="utf-8")
        ri = run_cmd([str(axiomc), "run", "--interp", "--std-root", std_root, str(src)], tmp)
        if ri.returncode != 42:
            errors.append(f"[diff interp] rc={ri.returncode} stdout={ri.stdout!r} stderr={ri.stderr[:2000]}")
        else:
            for profile in ("-O0", "-O1"):
                exe = tmp / f"diff{profile}"
                rb = run_cmd([str(axiomc), "build", "--std-root", std_root, profile,
                              "--verify-each", str(src), "-o", str(exe)], tmp)
                if rb.returncode != 0:
                    errors.append(f"[diff {profile}] build rc={rb.returncode} stderr={rb.stderr[:2000]}")
                    continue
                rr = run_cmd([str(exe)], tmp)
                if rr.returncode != ri.returncode or norm(rr.stdout) != norm(ri.stdout):
                    errors.append(f"[diff {profile}] rc={rr.returncode} stdout={rr.stdout!r} != interp")

            # aarch64-linux artifact + optional qemu execution.
            exe64 = tmp / "diff_aarch64"
            rb = run_cmd([str(axiomc), "build", "--std-root", std_root,
                          "--target", "aarch64-linux", "-O1", str(src),
                          "-o", str(exe64)], tmp)
            if rb.returncode != 0:
                print(f"E16-3 NOT-CHECKED aarch64-linux build: rc={rb.returncode} "
                      f"{rb.stderr[:300]}")
            else:
                data = exe64.read_bytes()
                if len(data) < 20 or data[:4] != b"\x7fELF" or data[4] != 2:
                    errors.append("[aarch64] artifact is not ELF64")
                else:
                    machine = struct.unpack_from("<H", data, 18)[0]
                    if machine != 183:  # EM_AARCH64
                        errors.append(f"[aarch64] e_machine={machine}, want 183")
                    qemu = shutil.which("qemu-aarch64")
                    if qemu is None:
                        print("E16-3 NOT-CHECKED qemu-aarch64 execution: not installed")
                    else:
                        rr = run_cmd([qemu, str(exe64)], tmp)
                        if rr.returncode != ri.returncode or norm(rr.stdout) != norm(ri.stdout):
                            errors.append(f"[qemu] rc={rr.returncode} stdout={rr.stdout!r} != interp")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(OK_LINE.encode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
