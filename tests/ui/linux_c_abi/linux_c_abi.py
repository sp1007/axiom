"""UI checks for T066/T659: .o/.a/--kind obj/lib/dll/--emit=obj/@link accepted; .so input rejected."""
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

    # --kind dll is a shared object since T659: accepted, ET_DYN ELF.
    so_out = os.path.join(out_dir, "libplain.so")
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", "--kind", "dll", plain, "-o", so_out],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("--kind dll failed: rc=%d out=%r" % (r.returncode, r.stdout[-300:]))
    with open(so_out, "rb") as f:
        head = f.read(18)
    if not head.startswith(b"\x7fELF") or head[16:18] != b"\x03\x00":
        die("--kind dll output is not ET_DYN ELF: %r" % (head,))

    # @link is accepted since T659 (dynamic mode records DT_NEEDED).
    link_ax = os.path.join(out_dir, "link_attr.ax")
    with open(link_ax, "w", encoding="utf-8", newline="\n") as f:
        f.write('module ui.linux_link_attr\n@link("c")\nextern "C" { fn puts(s: *const u8) -> i32; }\nfn main() -> i32 { 0 }\n')
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", link_ax, "-o", os.path.join(out_dir, "out3")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("@link build failed: rc=%d out=%r" % (r.returncode, r.stdout[-300:]))

    # --emit=obj succeeds and emits ELF
    r = subprocess.run([compiler, "inspect", std_arg, "--target", "x86_64-linux", "--emit=obj", plain],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0 or not r.stdout.startswith(b"\x7fELF"):
        die("inspect --emit=obj failed: rc=%d magic=%r stderr=%r" % (r.returncode, r.stdout[:8], r.stderr[-300:]))

    print("PASS ui_linux_c_abi")

if __name__ == "__main__":
    main()
