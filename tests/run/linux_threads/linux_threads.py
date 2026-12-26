"""Test driver for tests/run/linux_threads/ (T651j)."""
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


def check_basic(compiler: str, test_dir: str, tmp: str) -> None:
    src = os.path.join(test_dir, "basic_threads.ax")
    for opt in ("-O0", "-O1"):
        out = os.path.join(tmp, f"basic_threads_{opt[1:]}")
        build_linux(compiler, src, out, opt)
        # Verify PT_TLS exists via readelf.
        re = subprocess.run(
            ["wsl.exe", "--exec", "/usr/bin/readelf", "-lW", to_wsl_path(out)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if re.returncode != 0 or "TLS" not in re.stdout:
            raise RuntimeError(f"missing PT_TLS in {out}:\n{re.stdout}\n{re.stderr}")
        res = run_wsl(out)
        if res.returncode != 0 or "BASIC_THREADS_OK" not in res.stdout:
            raise RuntimeError(
                f"run failed ({opt}) rc={res.returncode}\n"
                f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
            )
    print("LINUX-THREADS basic PASS")


def check_stress50(compiler: str, test_dir: str, tmp: str) -> None:
    src = os.path.join(test_dir, "basic_threads.ax")
    for opt in ("-O0", "-O1"):
        out = os.path.join(tmp, f"stress_{opt[1:]}")
        build_linux(compiler, src, out, opt)
        for i in range(50):
            res = run_wsl(out, timeout=60)
            if res.returncode != 0 or "BASIC_THREADS_OK" not in res.stdout:
                raise RuntimeError(
                    f"stress failed ({opt}) iter={i} rc={res.returncode}\n"
                    f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
                )
    print("LINUX-THREADS stress50 PASS")


def check_heap_and_leaks(compiler: str, test_dir: str, tmp: str) -> None:
    src = os.path.join(test_dir, "heap_and_stack_leak.ax")
    for opt in ("-O0", "-O1"):
        out = os.path.join(tmp, f"heap_leak_{opt[1:]}")
        build_linux(compiler, src, out, opt)
        res = run_wsl(out, timeout=180)
        if res.returncode != 0 or "HEAP_LEAK_OK" not in res.stdout:
            raise RuntimeError(
                f"heap_leak failed ({opt}) rc={res.returncode}\n"
                f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
            )
    print("LINUX-THREADS heap_and_leaks PASS")


def main() -> int:
    if len(sys.argv) != 5:
        print("usage: linux_threads.py <compiler> <root> <tmp> <case>", file=sys.stderr)
        return 2
    compiler, _root, tmp, case = sys.argv[1:5]
    test_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(tmp, exist_ok=True)
    if case == "basic":
        check_basic(compiler, test_dir, tmp)
    elif case == "stress50":
        check_stress50(compiler, test_dir, tmp)
    elif case == "heap_leaks":
        check_heap_and_leaks(compiler, test_dir, tmp)
    else:
        print(f"unknown case: {case}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
