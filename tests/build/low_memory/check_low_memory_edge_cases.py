#!/usr/bin/env python3
"""T789 QA adversarial test:
1. Compile-error cleanup in multi-module `--low-memory` builds (zero leftover `.lm.*.obj`, non-zero exit, diagnostic emitted).
2. Single-file multi-module bundle (`module` splitting + `impl` method interface stripping + cross-module COMDAT generic dedup) parity between default and `--low-memory` (`-O0` and `-O1`).
"""

import subprocess
import sys
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd, capture_output=True)


def fail(msg):
    sys.stderr.write("FAIL: " + msg + "\n")
    sys.exit(1)


def test_error_cleanup(compiler: Path, tmp: Path):
    proj = tmp / "err_proj"
    src = proj / "src"
    src.mkdir(parents=True, exist_ok=True)

    (proj / "axiom.toml").write_text(
        '[package]\nname = "err_proj"\nversion = "0.1.0"\nkind = "exe"\n',
        encoding="utf-8",
    )
    (src / "a.ax").write_text(
        "module a\npub fn ok_val() -> i64 { 10i64 }\n",
        encoding="utf-8",
    )
    (src / "b.ax").write_text(
        'module b\nuse a.ok_val\npub fn bad_val() -> i64 {\n    let _ = ok_val()\n    "type_mismatch"\n}\n',
        encoding="utf-8",
    )
    (src / "main.ax").write_text(
        "module main\nuse b.bad_val\nfn main() -> i32 { bad_val() as i32 }\n",
        encoding="utf-8",
    )

    out_exe = tmp / "err_proj_lm.exe"
    if out_exe.exists():
        out_exe.unlink()

    res = run([str(compiler), "build", "-O0", "--low-memory", str(src / "main.ax"), "-o", str(out_exe)])
    if res.returncode == 0:
        fail("expected non-zero exit code for type error in module b under --low-memory")
    err_txt = res.stderr.decode("utf-8", "replace") + res.stdout.decode("utf-8", "replace")
    if not err_txt.strip():
        fail("expected diagnostic output for type error in module b under --low-memory")
    if out_exe.exists():
        fail("output exe should not exist after failed --low-memory build")
    leftovers = list(tmp.glob("*.lm.*.obj"))
    if leftovers:
        fail(f"leftover temp objects after failed --low-memory build: {[p.name for p in leftovers]}")


def test_single_file_multi_module_bundle(compiler: Path, tmp: Path):
    bundle = tmp / "single_bundle.ax"
    bundle.write_text(
        """module core_m

pub struct Counter {
    pub val: i64,
}

impl Counter {
    pub fn new(v: i64) -> Counter {
        Counter { val: v }
    }

    pub fn add(self: Counter, d: i64) -> i64 {
        self.val + d
    }
}

pub fn clamp_min<T>(x: i64, lo: i64, _tag: T) -> i64 {
    if x < lo { lo } else { x }
}

module calc_m

use std.io.println
use core_m.Counter
use core_m.clamp_min

pub fn compute() -> i64 {
    println("Xin chào thế giới")
    let c = Counter.new(40i64)
    let v = c.add(17i64)
    clamp_min<i64>(v, 10i64, 1i64)
}

module main_m

use core_m.clamp_min
use calc_m.compute

fn main() -> i32 {
    let r = compute()
    let fin = clamp_min<i64>(r, 50i64, 2i64)
    fin as i32
}
""",
        encoding="utf-8",
    )

    expected_utf8 = "Xin chào thế giới\n".encode("utf-8")

    for opt in ("-O0", "-O1"):
        def_exe = tmp / f"bundle_{opt}_def.exe"
        lm1_exe = tmp / f"bundle_{opt}_lm1.exe"
        lm2_exe = tmp / f"bundle_{opt}_lm2.exe"

        r_def = run([str(compiler), "build", opt, str(bundle), "-o", str(def_exe)])
        if r_def.returncode != 0 or not def_exe.exists():
            fail(f"{opt} bundle default build failed ({r_def.returncode}): {r_def.stderr.decode('utf-8', 'replace')}")

        r_lm1 = run([str(compiler), "build", opt, "--low-memory", str(bundle), "-o", str(lm1_exe)])
        if r_lm1.returncode != 0 or not lm1_exe.exists():
            fail(f"{opt} bundle --low-memory #1 failed ({r_lm1.returncode}): {r_lm1.stderr.decode('utf-8', 'replace')}")

        r_lm2 = run([str(compiler), "build", opt, "--low-memory", str(bundle), "-o", str(lm2_exe)])
        if r_lm2.returncode != 0 or not lm2_exe.exists():
            fail(f"{opt} bundle --low-memory #2 failed ({r_lm2.returncode}): {r_lm2.stderr.decode('utf-8', 'replace')}")

        if lm1_exe.read_bytes() != lm2_exe.read_bytes():
            fail(f"{opt}: bundle --low-memory builds are not deterministic")

        leftovers = list(tmp.glob("*.lm.*.obj"))
        if leftovers:
            fail(f"{opt}: leftover temp objects after bundle build: {[p.name for p in leftovers]}")

        run_def = run([str(def_exe)])
        run_lm = run([str(lm1_exe)])
        if run_def.returncode != 57 or run_lm.returncode != 57:
            fail(f"{opt}: bundle exit code mismatch def={run_def.returncode} lm={run_lm.returncode} (expected 57)")
        if run_def.stdout != run_lm.stdout:
            fail(f"{opt}: bundle stdout mismatch def={run_def.stdout!r} vs lm={run_lm.stdout!r}")
        if run_lm.stdout != expected_utf8 and run_lm.stdout != expected_utf8.replace(b"\n", b"\r\n"):
            fail(f"{opt}: bundle unexpected stdout {run_lm.stdout!r}")


def main():
    if len(sys.argv) != 3:
        fail("usage: check_low_memory_edge_cases.py <compiler> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    tmp = Path(sys.argv[2]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    test_error_cleanup(compiler, tmp)
    test_single_file_multi_module_bundle(compiler, tmp)
    print("low-memory edge-case checks passed")


if __name__ == "__main__":
    main()
