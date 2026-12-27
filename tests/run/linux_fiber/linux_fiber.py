"""Test driver for tests/run/linux_fiber/ (T651k)."""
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


CHECK_HELPER = """
fn check(cond: bool) {
    if !cond {
        let mut z: i64 = 0i64;
        let _ = 1i64 / z;
    }
}
"""


def main() -> int:
    if len(sys.argv) != 5:
        print("usage: linux_fiber.py <compiler> <root> <tmp> <case>", file=sys.stderr)
        return 2
    compiler, root, tmp, case = sys.argv[1:5]
    test_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(tmp, exist_ok=True)

    if case == "basic":
        src = os.path.join(test_dir, "fiber_basic.ax")
        for opt in ("-O0", "-O1"):
            out = os.path.join(tmp, f"fiber_basic_{opt[1:]}")
            build_linux(compiler, src, out, opt)
            res = run_wsl(out)
            if res.returncode != 0 or "LINUX_FIBER_BASIC_OK" not in res.stdout:
                raise RuntimeError(
                    f"fiber_basic failed ({opt}) rc={res.returncode}\n"
                    f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
                )
        print("LINUX-FIBER basic PASS")
    elif case == "mt_isolation":
        src = os.path.join(test_dir, "fiber_mt_isolation.ax")
        for opt in ("-O0", "-O1"):
            out = os.path.join(tmp, f"fiber_mt_isolation_{opt[1:]}")
            build_linux(compiler, src, out, opt)
            res = run_wsl(out)
            if res.returncode != 0 or "LINUX_FIBER_MT_OK" not in res.stdout:
                raise RuntimeError(
                    f"fiber_mt_isolation failed ({opt}) rc={res.returncode}\n"
                    f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
                )
        print("LINUX-FIBER mt_isolation PASS")
    elif case == "stdlib_suite":
        cases = [
            ("tests/std/fiber/src/fiber_ping_pong.axsrc", "fiber_ping_pong"),
            ("tests/std/fiber/src/fiber_nested.axsrc", "fiber_nested"),
            ("tests/std/fiber/src/fiber_host_contract.axsrc", "fiber_host_contract"),
            ("tests/std/fiber/src/fiber_panic_contained.axsrc", "fiber_panic_contained"),
            ("tests/std/fiber/src/fiber_stack_sizes.axsrc", "fiber_stack_sizes"),
            ("tests/std/fiber/src/fiber_scheduler_rr.axsrc", "fiber_scheduler_rr"),
            ("tests/std/fiber/src/qa_fiber_handle_reuse.axsrc", "qa_fiber_handle_reuse"),
            ("tests/std/fiber/src/qa_fiber_many.axsrc", "qa_fiber_many"),
            ("tests/std/fiber/src/qa_fiber_values.axsrc", "qa_fiber_values"),
        ]
        for rel, name in cases:
            src_orig = os.path.join(root, rel)
            src = os.path.join(tmp, f"{name}.ax")
            with open(src_orig, "r", encoding="utf-8") as rf:
                text = rf.read()
            if "fn check(" not in text:
                text = text + "\n" + CHECK_HELPER
            with open(src, "w", encoding="utf-8") as wf:
                wf.write(text)
            out = os.path.join(tmp, name)
            build_linux(compiler, src, out, "-O1")
            res = run_wsl(out)
            if res.returncode != 0:
                raise RuntimeError(
                    f"{name} failed rc={res.returncode}\n"
                    f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
                )
        print("LINUX-FIBER stdlib_suite PASS")
    else:
        print(f"unknown case: {case}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
