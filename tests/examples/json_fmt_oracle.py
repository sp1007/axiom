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


def assert_case(name, rn, ri, expected_rc, expected_stdout, expected_err_sub=None):
    for mode, r in (("native", rn), ("interp", ri)):
        if r.returncode != expected_rc:
            raise AssertionError(
                f"{name} [{mode}]: expected exit {expected_rc}, got {r.returncode}; stderr={r.stderr!r}"
            )
        if r.stdout != expected_stdout:
            raise AssertionError(
                f"{name} [{mode}]: stdout mismatch\nexpected: {expected_stdout!r}\ngot:      {r.stdout!r}"
            )
        if expected_err_sub is not None and expected_err_sub not in r.stderr:
            raise AssertionError(
                f"{name} [{mode}]: expected {expected_err_sub!r} in stderr, got {r.stderr!r}"
            )


def main():
    compiler = Path(sys.argv[1])
    root = Path(sys.argv[2])
    tmp = Path(sys.argv[3])
    src = root / "examples" / "json_fmt" / "main.ax"
    exe = tmp / "json_fmt.exe"

    b = subprocess.run([str(compiler), "build", "-o", str(exe), str(src)], capture_output=True, timeout=60)
    if b.returncode != 0:
        sys.stderr.write(b.stderr.decode("utf-8", "replace"))
        return 1

    sample = (root / "tests" / "examples" / "fixtures" / "sample.json").as_posix()
    invalid = (root / "tests" / "examples" / "fixtures" / "invalid.json").as_posix()

    expected_pretty = (
        '{\n'
        '  "greeting": "Xin chào thế giới",\n'
        '  "escape": "hello \\u0041\\u1234",\n'
        '  "nums": [\n'
        '    1,\n'
        '    -2.5,\n'
        '    true,\n'
        '    false,\n'
        '    null,\n'
        '    {}\n'
        '  ],\n'
        '  "empty": []\n'
        '}\n'
    ).encode("utf-8")

    # File input with UTF-8 + \uXXXX round-trip
    rn, ri = run_both(compiler, src, exe, [sample])
    assert_case("sample_file", rn, ri, 0, expected_pretty)

    # Stdin round-trip
    rn, ri = run_both(compiler, src, exe, [], stdin=expected_pretty)
    assert_case("stdin_roundtrip", rn, ri, 0, expected_pretty)

    # Invalid JSON -> exit 1 with line:column
    rn, ri = run_both(compiler, src, exe, [invalid])
    assert_case("invalid_file", rn, ri, 1, b"", expected_err_sub=b"3:17:")

    print("OK json_fmt: 3 cases (interp + native)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
