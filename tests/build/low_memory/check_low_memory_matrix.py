#!/usr/bin/env python3
"""T659c: three-module heap/TLS/extern project, normal vs `--low-memory`, Linux target.

Variants: plain (Vec in several modules), tls (@thread_local used cross-module),
no_mangle (extern "C" definition called cross-module). Also: two modules defining
the same strong @no_mangle symbol must stay a duplicate-symbol error.
"""
import os
import subprocess
import sys
from pathlib import Path

WANT = (42, "d1 d2 1241|121|51|3|1005|107|13|1001|")


def fail(msg):
    sys.stderr.write("FAIL: " + msg + "\n")
    sys.exit(1)


def main():
    if len(sys.argv) != 4:
        fail("usage: check_low_memory_matrix.py <compiler> <fixtures_dir> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    fixtures = Path(sys.argv[2]).resolve()
    tmp = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    # std root: fixtures is tests/build/low_memory/fixtures
    std_root = fixtures.parents[3] / "std"
    base = {n: (fixtures / "matrix" / "src" / (n + ".ax")).read_text(encoding="utf-8")
            for n in ("shape", "other", "main")}
    toml = (fixtures / "matrix" / "axiom.toml").read_text(encoding="utf-8")
    for variant in ("plain", "tls", "no_mangle"):
        text = dict(base)
        if variant != "tls":
            text["shape"] = text["shape"].replace("@thread_local pub static", "pub static")
        if variant != "no_mangle":
            text["other"] = text["other"].replace('@no_mangle pub extern "C" fn', "pub fn")
        d = tmp / variant
        (d / "src").mkdir(parents=True, exist_ok=True)
        (d / "axiom.toml").write_text(toml, encoding="utf-8")
        for n, s in text.items():
            (d / "src" / (n + ".ax")).write_text(s, encoding="utf-8", newline="\n")
        for opt in ("-O0", "-O1"):
            for lm in ([], ["--low-memory"]):
                out = d / "prog"
                if out.exists():
                    out.unlink()
                r = subprocess.run([str(compiler), "build", opt, *lm, "--target", "x86_64-linux",
                                    "--std-root", str(std_root), str(d / "src" / "main.ax"),
                                    "-o", str(out)], capture_output=True, text=True)
                if r.returncode != 0:
                    fail(f"{variant} {opt} {lm} build: {(r.stdout + r.stderr)[:300]}")
                if os.name == "nt":
                    continue
                q = subprocess.run([str(out)], capture_output=True, text=True)
                got = (q.returncode, q.stdout.replace("\n", "|"))
                if got != WANT:
                    fail(f"{variant} {opt} {lm} run: {got} != {WANT}")
    # Duplicate strong @no_mangle across modules: still an error, also --low-memory.
    d = tmp / "dup"
    (d / "src").mkdir(parents=True, exist_ok=True)
    (d / "axiom.toml").write_text(toml, encoding="utf-8")
    for n, s in base.items():
        extra = ""
        if n == "shape":
            extra = '\n@no_mangle pub extern "C" fn dup_sym(x: i64) -> i64 { x + 1 }\n'
        if n == "other":
            extra = '\n@no_mangle pub extern "C" fn dup_sym(x: i64) -> i64 { x + 2 }\n'
        (d / "src" / (n + ".ax")).write_text(s + extra, encoding="utf-8", newline="\n")
    for lm in ([], ["--low-memory"]):
        r = subprocess.run([str(compiler), "build", "-O0", *lm, "--target", "x86_64-linux",
                            "--std-root", str(std_root), str(d / "src" / "main.ax"),
                            "-o", str(d / "prog")], capture_output=True, text=True)
        if r.returncode == 0 or "AX_LINK_DUPLICATE_SYMBOL" not in (r.stdout + r.stderr):
            fail(f"dup {lm}: expected AX_LINK_DUPLICATE_SYMBOL, rc={r.returncode} {(r.stdout + r.stderr)[:300]}")
    print("low-memory matrix checks passed")


if __name__ == "__main__":
    main()
