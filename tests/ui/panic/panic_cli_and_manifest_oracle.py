import pathlib
import subprocess
import sys


def main():
    compiler, tmp_dir, root_dir = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    std_root = str(root_dir / "std")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Invalid CLI --panic value -> exit 2 + AX_DRIVER_INVALID_PANIC_STRATEGY
    src1 = tmp_dir / "main1.ax"
    src1.write_text("fn main() -> i32 { return 0; }\n", encoding="utf-8", newline="\n")
    r1 = subprocess.run([compiler, "check", "--std-root", std_root, "--panic", "bogus", str(src1)],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r1.returncode != 2 or "AX_DRIVER_INVALID_PANIC_STRATEGY" not in (r1.stdout + r1.stderr):
        print("FAIL case 1:", r1.returncode, r1.stdout, r1.stderr)
        sys.exit(1)

    # 2. axiom.toml [profile.release] panic = "unwind" + --profile freestanding -> AX_DRIVER_PROFILE_FORBIDDEN_CAP
    pkg2 = tmp_dir / "pkg_free_unw"
    (pkg2 / "src").mkdir(parents=True, exist_ok=True)
    (pkg2 / "axiom.toml").write_text(
        '[package]\nname = "pkg_free_unw"\nversion = "0.1.0"\nprofile = "freestanding"\n\n[profile.release]\npanic = "unwind"\n',
        encoding="utf-8", newline="\n"
    )
    (pkg2 / "src" / "main.ax").write_text(
        '@entry\npub extern "C" fn _start() -> never { loop {} }\n',
        encoding="utf-8", newline="\n"
    )
    r2 = subprocess.run([compiler, "check", "--std-root", std_root, str(pkg2 / "src" / "main.ax")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r2.returncode == 0 or "AX_DRIVER_PROFILE_FORBIDDEN_CAP" not in (r2.stdout + r2.stderr):
        print("FAIL case 2:", r2.returncode, r2.stdout, r2.stderr)
        sys.exit(1)

    # 3. axiom.toml invalid panic strategy -> AX_DRIVER_INVALID_PANIC_STRATEGY
    pkg3 = tmp_dir / "pkg_bad_panic"
    (pkg3 / "src").mkdir(parents=True, exist_ok=True)
    (pkg3 / "axiom.toml").write_text(
        '[package]\nname = "pkg_bad_panic"\nversion = "0.1.0"\npanic = "bogus"\n',
        encoding="utf-8", newline="\n"
    )
    (pkg3 / "src" / "main.ax").write_text("fn main() -> i32 { return 0; }\n", encoding="utf-8", newline="\n")
    r3 = subprocess.run([compiler, "check", "--std-root", std_root, str(pkg3 / "src" / "main.ax")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r3.returncode == 0 or "AX_DRIVER_INVALID_PANIC_STRATEGY" not in (r3.stdout + r3.stderr):
        print("FAIL case 3:", r3.returncode, r3.stdout, r3.stderr)
        sys.exit(1)

    print("T522-PANIC-CLI-MANIFEST-OK")


if __name__ == "__main__":
    main()
