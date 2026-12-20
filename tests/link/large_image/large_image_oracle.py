#!/usr/bin/env python3
"""T786 (ADR-0064 D4, SPEC-76 AXS-MEM-006): 300 MiB streaming link + run test.

usage: large_image_oracle.py <axiomc> <tmp_dir> <repo_root> [--no-budget]

Generates a COFF x64 object with 300 MiB of pseudo-random `.rdata` (deterministic from `--seed 1`) and a 4 MiB `.text`
blob (including a REL32 relocation straddling the 1 MiB streaming chunk boundary and a tail function at 4 MiB - 16),
links it with an Axiom `main` using `--mem-report`, runs the resulting ~304 MiB PE32+ executable to verify the exact
64-bit FNV-1a checksum on stdout, and enforces ADR-0064 D2 budget B7:
    linker peak RSS <= largest input section (300 MiB) + 64 MiB + tables (8 MiB allowance) = 372 MiB.
All temporary files (~610 MiB total) are removed in `finally`.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MIB = 1 << 20
RDATA_SIZE = 300 * MIB
TEXT_SIZE = 4 * MIB
SEED = 1
# B7: largest input section (300 MiB) + 64 MiB + symbol/relocation tables (~few KB; 8 MiB allowance for driver/tables).
B7_LIMIT_MB = 300.0 + 64.0 + 8.0

TOTAL_RE = re.compile(r"^mem: total (?P<rest>.*)$", re.M)


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def run(cmd, timeout=600):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def parse_mem_total(text):
    m = None
    for m in TOTAL_RE.finditer(text):
        pass
    if m is None:
        return None
    fields = dict(re.findall(r"(\w+)=([\d.]+)", m.group("rest")))
    out = {}
    if "peak_rss" in fields:
        out["rss_mb"] = float(fields["peak_rss"])
    elif "ws_peak" in fields and "commit_peak" in fields:
        out["rss_mb"] = max(float(fields["ws_peak"]), float(fields["commit_peak"]))
    if "ws_peak" in fields:
        out["ws_mb"] = float(fields["ws_peak"])
    if "commit_peak" in fields:
        out["commit_mb"] = float(fields["commit_peak"])
    if "heap_peak" in fields:
        out["heap_peak_mb"] = float(fields["heap_peak"]) / float(MIB)
    return out


def make_main_ax(rdata_size):
    q1 = rdata_size // 4
    mid = rdata_size // 2
    q3 = (rdata_size * 3) // 4
    end = rdata_size - 64
    offsets = [
        0, 1, 7, 63, 4095, 4096,
        (1 << 20) - 1, 1 << 20, (1 << 20) + 1,
        q1, q1 + 17, q1 + 63,
        mid, mid + 31, mid + 63,
        q3, q3 + 19, q3 + 63,
        end, end + 15, end + 63,
    ]
    lines = [
        "module large_image_main",
        "",
        "use std.core.host.stdio",
        "use std.core.host.write",
        "",
        "@intrinsic",
        "fn wrapping_mul_u64(a: u64, b: u64) -> u64 { 0u64 }",
        "",
        "@intrinsic",
        "unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }",
        "",
        'extern "C" {',
        "    fn lg_p0() -> *const u8;",
        "    fn lg_pmid() -> *const u8;",
        "    fn lg_pend() -> *const u8;",
        "    fn lg_bnd() -> u64;",
        "    fn lg_tail() -> u64;",
        "}",
        "",
        "fn fnv_step(h: u64, b: u8) -> u64 {",
        "    wrapping_mul_u64(h ^ (b as u64), 1099511628211u64)",
        "}",
        "",
        "fn print_hex_u64(v: u64) {",
        "    let mut buf: [17]u8 = [0u8; 17];",
        "    let mut i: usize = 0;",
        "    while i < 16 {",
        "        let shift: u64 = ((15 - i) * 4) as u64;",
        "        let nib: u8 = ((v >> shift) & 15u64) as u8;",
        "        buf[i] = if nib < 10u8 { 48u8 + nib } else { 87u8 + nib };",
        "        i = i + 1;",
        "    }",
        "    buf[16] = 10u8;",
        "    let h = stdio(1u32);",
        "    let _ = unsafe { write(h, address_of(buf[0]), 17) };",
        "}",
        "",
        "pub fn main() -> i32 {",
        "    let base = unsafe { lg_p0() };",
        "    let mut h: u64 = 14695981039346656037u64;",
    ]
    for off in offsets:
        lines.append("    h = fnv_step(h, unsafe { *(base + %d) });" % off)
    lines.extend([
        "    let pmid = unsafe { lg_pmid() };",
        "    let pend = unsafe { lg_pend() };",
        "    h = fnv_step(h, unsafe { *pmid });",
        "    h = fnv_step(h, unsafe { *pend });",
        "    h = fnv_step(h, (unsafe { lg_bnd() } & 255u64) as u8);",
        "    h = fnv_step(h, (unsafe { lg_tail() } & 255u64) as u8);",
        "    print_hex_u64(h);",
        "    return 0;",
        "}",
        "",
    ])
    return "\n".join(lines)


def main(argv):
    no_budget = "--no-budget" in argv
    pos = [a for a in argv[1:] if a != "--no-budget"]
    compiler = str(Path(pos[0]).resolve())
    tmp_root = Path(pos[1])
    root = Path(pos[2]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="large-image-", dir=str(tmp_root)))
    gen = str(root / "tools" / "gen_coff_obj.py")
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []

    try:
        obj_path = tmp / "large.obj"
        rc, out, err = run([
            sys.executable, gen, str(obj_path),
            "--mode", "large",
            "--rdata-size", str(RDATA_SIZE),
            "--text-size", str(TEXT_SIZE),
            "--seed", str(SEED),
            "--print-checksum",
        ], timeout=300)
        expect(rc == 0, "gen_coff_obj --mode large failed: %s %s" % (out, err))
        want_csum = out.strip()
        expect(len(want_csum) == 16, "bad checksum from gen_coff_obj: %r" % want_csum)
        expect(obj_path.stat().st_size >= RDATA_SIZE + TEXT_SIZE,
               "large.obj too small: %d" % obj_path.stat().st_size)

        main_ax = tmp / "main.ax"
        main_ax.write_text(make_main_ax(RDATA_SIZE), encoding="utf-8", newline="\n")
        out_exe = tmp / "large.exe"

        rc, out, err = run(
            [compiler, "build", "--mem-report"] + std_args + ["-o", str(out_exe), str(main_ax), str(obj_path)],
            timeout=600,
        )
        expect(rc == 0, "link failed (rc=%d):\nstdout:\n%s\nstderr:\n%s" % (rc, out[:1500], err[:1500]))
        expect(out_exe.exists(), "output exe not created")
        expect(out_exe.stat().st_size >= RDATA_SIZE + TEXT_SIZE,
               "output exe too small: %d" % out_exe.stat().st_size)

        mem = parse_mem_total(out + "\n" + err)
        expect(mem is not None and "rss_mb" in mem,
               "missing mem: total line in --mem-report output:\n%s\n%s" % (out[:1000], err[:1000]))
        rss_mb = mem["rss_mb"]
        heap_mb = mem.get("heap_peak_mb", -1.0)
        print("LARGE-IMAGE metrics: rss_mb=%.1f heap_peak_mb=%.1f limit_mb=%.1f" % (rss_mb, heap_mb, B7_LIMIT_MB))
        if not no_budget:
            expect(rss_mb <= B7_LIMIT_MB,
                   "B7 budget exceeded: peak RSS %.1f MB > %.1f MB (heap_peak=%.1f MB)" % (rss_mb, B7_LIMIT_MB, heap_mb))

        # Run the 304 MiB executable and verify exact checksum on stdout
        rc_run, out_run, err_run = run([str(out_exe)], timeout=120)
        expect(rc_run == 0, "large.exe exited %d: %s" % (rc_run, err_run[:500]))
        got_csum = out_run.strip()
        expect(got_csum == want_csum,
               "checksum mismatch: got %r, expected %r" % (got_csum, want_csum))
    except OracleError as e:
        print("LARGE-IMAGE FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)

    print("LARGE-IMAGE ok (checksum=%s)" % want_csum)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
