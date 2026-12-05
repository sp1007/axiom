import subprocess
import sys
from pathlib import Path


def run_both(compiler, src, exe, args, stdin=None):
    rn = subprocess.run([str(exe)] + args, input=stdin, capture_output=True, timeout=30)
    ri = subprocess.run(
        [str(compiler), "run", "--interp", str(src)] + (["--"] + args if args else []),
        input=stdin,
        capture_output=True,
        timeout=60,
    )
    return rn, ri


def assert_case(name, rn, ri, expected_rc, expected_stdout):
    for mode, r in (("native", rn), ("interp", ri)):
        if r.returncode != expected_rc:
            raise AssertionError(
                f"{name} [{mode}]: expected exit {expected_rc}, got {r.returncode}; stderr={r.stderr!r}"
            )
        if r.stdout != expected_stdout:
            raise AssertionError(
                f"{name} [{mode}]: stdout mismatch\nexpected: {expected_stdout!r}\ngot:      {r.stdout!r}"
            )


def main():
    compiler = Path(sys.argv[1])
    root = Path(sys.argv[2])
    tmp = Path(sys.argv[3])
    src = root / "examples" / "wc" / "main.ax"
    exe = tmp / "wc.exe"

    b = subprocess.run([str(compiler), "build", "-o", str(exe), str(src)], capture_output=True, timeout=60)
    if b.returncode != 0:
        sys.stderr.write(b.stderr.decode("utf-8", "replace"))
        return 1

    vn = (root / "tests" / "examples" / "fixtures" / "hello_vn.txt").as_posix()
    ascii_f = (root / "tests" / "examples" / "fixtures" / "ascii.txt").as_posix()
    # hello_vn.txt: "Xin chào thế giới\nAxiom CLI example\n" -> 2 lines, 7 words, 36 chars, 41 bytes
    # ascii.txt:    "Alpha Beta\nalpha gamma\nDELTA\n"       -> 3 lines, 5 words, 29 chars, 29 bytes
    # total:                                                -> 5 lines, 12 words, 65 chars, 70 bytes

    rn, ri = run_both(compiler, src, exe, [], stdin="Xin chào thế giới\n".encode("utf-8"))
    assert_case("stdin_vn", rn, ri, 0, b"       1       4      18      23\n")

    rn, ri = run_both(compiler, src, exe, [vn])
    assert_case("single_file", rn, ri, 0, f"       2       7      36      41 {vn}\n".encode("utf-8"))

    rn, ri = run_both(compiler, src, exe, [vn, ascii_f])
    expected_multi = (
        f"       2       7      36      41 {vn}\n"
        f"       3       5      29      29 {ascii_f}\n"
        f"       5      12      65      70 total\n"
    ).encode("utf-8")
    assert_case("multi_file", rn, ri, 0, expected_multi)

    missing = (root / "tests" / "examples" / "fixtures" / "does_not_exist.txt").as_posix()
    rn, ri = run_both(compiler, src, exe, [missing])
    assert_case("missing_file", rn, ri, 1, b"")

    print("OK wc: 4 cases (interp + native)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
