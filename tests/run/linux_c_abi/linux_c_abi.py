"""Run T066 SysV AMD64 C ABI interoperability test at -O0 and -O1 in WSL."""
import os
import subprocess
import sys

def die(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)

def to_wsl(path):
    p = os.path.abspath(path).replace("\\", "/")
    if len(p) >= 2 and p[1] == ":":
        return "/mnt/" + p[0].lower() + p[2:]
    return p

def run_target(exe_path):
    if os.name == "nt":
        return subprocess.run(["wsl.exe", "--exec", to_wsl(exe_path)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return subprocess.run([exe_path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

def main():
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    out_dir = os.path.join(os.path.abspath(sys.argv[3]), "linux_c_abi")
    os.makedirs(out_dir, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    c_src = os.path.join(here, "c_abi.c")
    c_obj = os.path.join(out_dir, "c_abi.o")
    ax_src = os.path.join(here, "main.ax")
    std_arg = "--std-root=" + os.path.join(root, "std")

    # Compile C fixture on the fly into temp out_dir (never depend on git-ignored files).
    cr = subprocess.run(
        ["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-ffreestanding", "-fno-stack-protector", "-mno-red-zone", c_src, "-o", c_obj],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    if cr.returncode != 0:
        die("clang failed to compile c_abi.c:\n%s" % cr.stdout.decode("utf-8", "replace"))

    for opt in ([], ["-O1"]):
        tag = "O1" if opt else "O0"
        exe = os.path.join(out_dir, "linux_c_abi_" + tag)
        cmd = [compiler, "build", std_arg, "--target", "x86_64-linux"] + opt + [ax_src, c_obj, "-o", exe]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            die("%s build failed (rc=%d):\n%s" % (tag, r.returncode, r.stdout.decode("utf-8", "replace")))
        wr = run_target(exe)
        if wr.returncode != 0:
            die("%s run failed (rc=%d):\n%s" % (tag, wr.returncode, wr.stdout.decode("utf-8", "replace")))

    # Test --kind obj emits valid ELF64 .o
    obj_out = os.path.join(out_dir, "main_test.o")
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", "--kind", "obj", ax_src, "-o", obj_out],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("--kind obj failed:\n%s" % r.stdout.decode("utf-8", "replace"))
    with open(obj_out, "rb") as f:
        magic = f.read(4)
    if magic != b"\x7fELF":
        die("--kind obj did not produce ELF magic: %r" % magic)

    # Test end-to-end --kind lib + -L/-l static archive linking and execution in WSL.
    lib_dir = os.path.join(out_dir, "libtest")
    os.makedirs(lib_dir, exist_ok=True)
    lib_src = os.path.join(lib_dir, "mathlib.ax")
    with open(lib_src, "w", encoding="utf-8", newline="\n") as f:
        f.write('module mathlib\n@no_mangle\npub extern "C" fn ax_lib_mul_add(a: i64, b: i64, c: i64) -> i64 { a * b + c }\n')
    lib_out = os.path.join(lib_dir, "libmathlib.a")
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", "--kind", "lib", lib_src, "-o", lib_out],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("--kind lib failed:\n%s" % r.stdout.decode("utf-8", "replace"))
    with open(lib_out, "rb") as f:
        ar_magic = f.read(8)
    if ar_magic != b"!<arch>\n":
        die("--kind lib did not produce GNU ar magic: %r" % ar_magic)

    use_lib_src = os.path.join(lib_dir, "use_lib.ax")
    with open(use_lib_src, "w", encoding="utf-8", newline="\n") as f:
        f.write('module use_lib\nextern "C" { fn ax_lib_mul_add(a: i64, b: i64, c: i64) -> i64; }\nfn main() -> i32 { if unsafe { ax_lib_mul_add(6, 7, 10) } == 52 { 0 } else { 1 } }\n')
    use_lib_exe = os.path.join(lib_dir, "use_lib")
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", use_lib_src, "-L", lib_dir, "-l", "mathlib", "-o", use_lib_exe],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("-L/-l link failed:\n%s" % r.stdout.decode("utf-8", "replace"))
    wr = run_target(use_lib_exe)
    if wr.returncode != 0:
        die("-L/-l run failed (rc=%d):\n%s" % (wr.returncode, wr.stdout.decode("utf-8", "replace")))

    check_archive_chain(compiler, std_arg, out_dir)

    print("PASS linux_c_abi")

def check_archive_chain(compiler, std_arg, out_dir):
    """Members are pulled on demand: `chain_b` sits before its user, and the unused member must stay out."""
    d = os.path.join(out_dir, "chain")
    os.makedirs(d, exist_ok=True)
    members = (
        ("chain_b.c", "long chain_b(long x) { return x + 2; }\n"),
        ("chain_a.c", "long chain_b(long x);\nlong chain_a(long x) { return chain_b(x) * 3; }\n"),
        ("unused.c", "long not_there(void);\nlong unused_fn(void) { return not_there(); }\n"),
    )
    objs = []
    for name, text in members:
        src = os.path.join(d, name)
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        obj = src[:-2] + ".o"
        r = subprocess.run(["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-ffreestanding", src, "-o", obj],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            die("clang failed on %s:\n%s" % (name, r.stdout.decode("utf-8", "replace")))
        objs.append(obj)
    lib = os.path.join(d, "libchain.a")
    if os.path.exists(lib):
        os.remove(lib)
    ar = ["wsl.exe", "--exec", "ar"] if os.name == "nt" else ["ar"]
    as_target = to_wsl if os.name == "nt" else os.path.abspath
    r = subprocess.run(ar + ["rcs", as_target(lib)] + [as_target(o) for o in objs],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("ar failed:\n%s" % r.stdout.decode("utf-8", "replace"))
    use = os.path.join(d, "use_chain.ax")
    with open(use, "w", encoding="utf-8", newline="\n") as f:
        f.write('module use_chain\nextern "C" { fn chain_a(x: i64) -> i64; }\n'
                'fn main() -> i32 { if unsafe { chain_a(5) } == 21 { 0 } else { 1 } }\n')
    exe = os.path.join(d, "use_chain")
    r = subprocess.run([compiler, "build", std_arg, "--target", "x86_64-linux", use, "-L", d, "-l", "chain", "-o", exe],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("chained archive link failed:\n%s" % r.stdout.decode("utf-8", "replace"))
    wr = run_target(exe)
    if wr.returncode != 0:
        die("chained archive run failed (rc=%d):\n%s" % (wr.returncode, wr.stdout.decode("utf-8", "replace")))

if __name__ == "__main__":
    main()
