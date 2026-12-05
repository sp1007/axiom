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
    src = root / "examples" / "grep" / "main.ax"
    exe = tmp / "grep.exe"

    b = subprocess.run([str(compiler), "build", "-o", str(exe), str(src)], capture_output=True, timeout=60)
    if b.returncode != 0:
        sys.stderr.write(b.stderr.decode("utf-8", "replace"))
        return 1

    vn = (root / "tests" / "examples" / "fixtures" / "hello_vn.txt").as_posix()
    ascii_f = (root / "tests" / "examples" / "fixtures" / "ascii.txt").as_posix()

    # Exact UTF-8 match
    rn, ri = run_both(compiler, src, exe, ["chào", vn])
    assert_case("utf8_match", rn, ri, 0, "Xin chào thế giới\n".encode("utf-8"))

    # -i and -n flags
    rn, ri = run_both(compiler, src, exe, ["-in", "alpha", ascii_f])
    assert_case("case_fold_line_no", rn, ri, 0, b"1:Alpha Beta\n2:alpha gamma\n")

    # -c across multiple files
    rn, ri = run_both(compiler, src, exe, ["-c", "a", vn, ascii_f])
    expected_c = f"{vn}:1\n{ascii_f}:2\n".encode("utf-8")
    assert_case("multi_count", rn, ri, 0, expected_c)

    # No match -> exit 1
    rn, ri = run_both(compiler, src, exe, ["zzzzzz", ascii_f])
    assert_case("no_match", rn, ri, 1, b"")

    # Missing file -> exit 2
    missing = (root / "tests" / "examples" / "fixtures" / "does_not_exist.txt").as_posix()
    rn, ri = run_both(compiler, src, exe, ["alpha", missing])
    assert_case("missing_file", rn, ri, 2, b"")

    # Stdin search
    rn, ri = run_both(compiler, src, exe, ["-n", "thế"], stdin="Xin chào thế giới\nbye\n".encode("utf-8"))
    assert_case("stdin_search", rn, ri, 0, "1:Xin chào thế giới\n".encode("utf-8"))

    print("OK grep: 6 cases (interp + native)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
