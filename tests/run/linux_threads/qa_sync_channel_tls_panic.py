"""QA adversarial test driver for tests/run/linux_threads/qa_sync_channel_tls_panic.ax (T651j)."""
import os
import subprocess
import sys


def to_wsl_path(win_path: str) -> str:
    p = os.path.abspath(win_path).replace("\\", "/")
    if len(p) >= 2 and p[1] == ":":
        return f"/mnt/{p[0].lower()}{p[2:]}"
    return p


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: qa_sync_channel_tls_panic.py <compiler> <root> <tmp>", file=sys.stderr)
        return 2
    compiler, root, tmp = sys.argv[1:4]
    test_dir = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(test_dir, "qa_sync_channel_tls_panic.ax")
    std_root = os.path.join(root, "std")
    os.makedirs(tmp, exist_ok=True)
    for opt in ("-O0", "-O1"):
        out = os.path.join(tmp, f"qa_sync_channel_tls_panic_{opt[1:]}")
        cmd = [compiler, "build", f"--std-root={std_root}", "--target", "x86_64-linux", opt, src, "-o", out]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode != 0:
            print(f"build failed ({opt}) rc={res.returncode}\n{res.stdout}\n{res.stderr}", file=sys.stderr)
            return 1
        rr = subprocess.run(["wsl.exe", "--exec", to_wsl_path(out)], capture_output=True, text=True, timeout=120)
        if rr.returncode != 0 or "QA_SYNC_CHANNEL_TLS_PANIC_OK" not in rr.stdout:
            print(f"run failed ({opt}) rc={rr.returncode}\nstdout:\n{rr.stdout}\nstderr:\n{rr.stderr}", file=sys.stderr)
            return 1
    print("LINUX-THREADS qa_sync_channel_tls_panic PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
