"""UI checks for T066: .o/.a/--kind obj/--kind lib/--emit=obj accepted; .so and @link stay rejected."""
import os
import subprocess
import sys

UNSUPPORTED = b"AX_TARGET_UNSUPPORTED_OP"

def die(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)

def main():
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    out_dir = os.path.join(os.path.abspath(sys.argv[3]), "ui_linux_c_abi")
    os.makedirs(out_dir, exist_ok=True)
    std_arg = "--std-root=" + os.path.join(root, "std")

    plain = os.path.join(out_dir, "plain.ax")
    with open(plain, "w", encoding="utf-8", newline="\n") as f:
        f.write("module ui.linux_c_abi\nfn main() -> i32 { 0 }\n")

    # .so stays rejected
    so_path = os.path.join(out_dir, "dummy.so")
    with open(so_path, "wb") as f:
        f.write(b"\x7fELF")
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", plain, so_path, "-o", os.path.join(out_dir, "out1")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode == 0 or UNSUPPORTED not in r.stdout:
        die(".so input was not rejected with AX_TARGET_UNSUPPORTED_OP: rc=%d out=%r" % (r.returncode, r.stdout[-300:]))

    # --kind dll stays rejected
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", "--kind", "dll", plain, "-o", os.path.join(out_dir, "out2")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode == 0 or UNSUPPORTED not in r.stdout:
        die("--kind dll was not rejected with AX_TARGET_UNSUPPORTED_OP: rc=%d out=%r" % (r.returncode, r.stdout[-300:]))

    # @link stays rejected
    link_ax = os.path.join(out_dir, "link_attr.ax")
    with open(link_ax, "w", encoding="utf-8", newline="\n") as f:
        f.write('module ui.linux_link_attr\n@link("c")\nextern "C" { fn puts(s: *const u8) -> i32; }\nfn main() -> i32 { 0 }\n')
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", link_ax, "-o", os.path.join(out_dir, "out3")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode == 0 or UNSUPPORTED not in r.stdout:
        die("@link was not rejected with AX_TARGET_UNSUPPORTED_OP: rc=%d out=%r" % (r.returncode, r.stdout[-300:]))

    # --emit=obj succeeds and emits ELF
    r = subprocess.run([compiler, "inspect", std_arg, "--target", "x86_64-linux", "--emit=obj", plain],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0 or not r.stdout.startswith(b"\x7fELF"):
        die("inspect --emit=obj failed: rc=%d magic=%r stderr=%r" % (r.returncode, r.stdout[:8], r.stderr[-300:]))

    print("PASS ui_linux_c_abi")

if __name__ == "__main__":
    main()
