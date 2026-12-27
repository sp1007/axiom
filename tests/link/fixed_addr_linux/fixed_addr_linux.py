"""Test driver for tests/link/fixed_addr_linux/ (T651k)."""
import os
import subprocess
import sys


def to_wsl_path(win_path: str) -> str:
    p = os.path.abspath(win_path).replace("\\", "/")
    if len(p) >= 2 and p[1] == ":":
        return f"/mnt/{p[0].lower()}{p[2:]}"
    return p


def build_linux(compiler: str, src: str, out: str, opt: str) -> None:
    cmd = [compiler, "build", "--target", "x86_64-linux", opt, src, "-o", out]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if res.returncode != 0:
        raise RuntimeError(
            f"build failed ({opt}) rc={res.returncode}\ncmd: {cmd}\n"
            f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )


def run_wsl(binary: str, timeout: int = 120) -> subprocess.CompletedProcess:
    wsl_bin = to_wsl_path(binary)
    return subprocess.run(
        ["wsl.exe", "--exec", wsl_bin],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: fixed_addr_linux.py <compiler> <root> <tmp>", file=sys.stderr)
        return 2
    compiler, _root, tmp = sys.argv[1:4]
    test_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(tmp, exist_ok=True)
    for name, marker in (("fixed_addr_rw.ax", "LINUX_FIXED_ADDR_OK"), ("fixed_addr_edge.ax", "LINUX_FIXED_ADDR_EDGE_OK")):
        src = os.path.join(test_dir, name)
        stem = name[:-3]
        for opt in ("-O0", "-O1"):
            out = os.path.join(tmp, f"{stem}_{opt[1:]}")
            build_linux(compiler, src, out, opt)
            # Ensure no Windows symbols leak into the Linux ELF image (AXS-ELFS-057).
            nm = subprocess.run(
                ["wsl.exe", "--exec", "/usr/bin/readelf", "-sW", to_wsl_path(out)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            for bad in ("KERNEL32.dll$", "VirtualAlloc", "VirtualQuery"):
                if bad in nm.stdout:
                    raise RuntimeError(f"forbidden symbol {bad} in {out}")
            res = run_wsl(out)
            if res.returncode != 0 or marker not in res.stdout:
                raise RuntimeError(
                    f"{stem} failed ({opt}) rc={res.returncode}\n"
                    f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
                )
    # Verify compile-time AX_UNSAFE_AT_OVERLAP diagnostic works on x86_64-linux.
    ov_src = os.path.join(tmp, "overlap_err.ax")
    with open(ov_src, "w", encoding="utf-8") as wf:
        wf.write(
            "module test.fixed_addr_overlap\n"
            "@at(0x5000_8000)\n"
            "unsafe static mut A: u64 = 1u64\n"
            "@at(0x5000_8004)\n"
            "unsafe static mut B: u32 = 2u32\n"
            "pub fn main() -> i32 { 0 }\n"
        )
    ov_out = os.path.join(tmp, "overlap_err")
    ov_res = subprocess.run(
        [compiler, "build", "--target", "x86_64-linux", ov_src, "-o", ov_out],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if ov_res.returncode == 0 or "address range overlaps an earlier fixed-address declaration" not in (ov_res.stdout + ov_res.stderr):
        raise RuntimeError(
            f"expected overlap diagnostic on linux, rc={ov_res.returncode}\n"
            f"stdout:\n{ov_res.stdout}\nstderr:\n{ov_res.stderr}"
        )
    print("LINUX-FIXED-ADDR PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
