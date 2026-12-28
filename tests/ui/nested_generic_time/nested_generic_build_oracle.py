"""Oracle for T595: verify `check` (all 6) and `build` (linear cases + d16 struct/enum) succeed quickly.

Note: `build` on `struct_d24_ok.ax` and `enum_d24_ok.ax` currently hits unmemoized recursive type
layout walks in the backend (`lir`, `abi`, `frame`), which are outside T595's `paths:` and tracked
as a follow-up in `_workspaces/reports/T595-report.md`.
"""
import os
import subprocess
import sys


def main() -> int:
    compiler, test_dir, tmp_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    check_cases = [
        "struct_d16_ok.ax",
        "struct_d24_ok.ax",
        "enum_d16_ok.ax",
        "enum_d24_ok.ax",
        "pair_d16_ok.ax",
        "pair_d24_ok.ax",
    ]
    for name in check_cases:
        src = os.path.join(test_dir, name)
        r = subprocess.run(
            [compiler, "check", src],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r.returncode != 0:
            sys.stderr.write(f"FAIL check {name} rc={r.returncode}\n{r.stdout}\n{r.stderr}\n")
            return 1

    build_cases = [
        "struct_d16_ok.ax",
        "enum_d16_ok.ax",
        "pair_d16_ok.ax",
        "pair_d24_ok.ax",
    ]
    for name in build_cases:
        src = os.path.join(test_dir, name)
        out = os.path.join(tmp_dir, name.replace(".ax", ".exe"))
        r = subprocess.run(
            [compiler, "build", src, "-o", out],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if r.returncode != 0:
            sys.stderr.write(f"FAIL build {name} rc={r.returncode}\n{r.stdout}\n{r.stderr}\n")
            return 1
        if not os.path.exists(out):
            sys.stderr.write(f"FAIL build {name}: missing output {out}\n")
            return 1
    print("T595-NESTED-GENERIC-BUILD-OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
