#!/usr/bin/env python3
"""Can the frozen Stage-0 compiler still read the compiler? (seconds, about 100 MB; Windows and Linux)

    python tools/axiom0_parse_check.py [--root DIR] [--axiom0 PATH]

The Windows bootstrap starts with axiom0 compiling the complete compiler. axiom0 is frozen and knows less syntax than
axiomc (`a.x < b.x {`), and a Linux host never runs it, so such a line was seen only by the Windows CI (T588y). This tool
builds axiom0 with clang or gcc (kept in _workspaces/artifacts/axiom0-parse, one per content of its sources), assembles
the Windows bundle of DIR and lets axiom0 parse it. Only the syntax is checked: type errors of axiom0 are left to stage 1.

Exit 0 readable, 1 not readable (or the bundle cannot be assembled), 2 the check cannot run (no C compiler ...).
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ASSEMBLE = """import sys
sys.dont_write_bytecode = True
root, out = sys.argv[1:3]
sys.path[:0] = [root + "/tests/selfhost/obj_link_driver", root + "/tests/selfhost"]
import gen_obj_link_driver_tests as gen
with open(out, "w", encoding="utf-8", newline="\\n") as f:
    f.write(gen.axiomc_bundle_text("x86_64-windows"))
"""


# The host calls of axiom0's interpreter need windows.h. Parsing never reaches them, so a POSIX build
# replaces the file by functions that abort (axiom0 is frozen, the file itself cannot be changed).
WINDOWS_ONLY = os.path.join("interp", "host.c")


class CannotRun(Exception):
    pass


def c_files(src):
    return sorted(os.path.join(d, f) for d, _, fs in os.walk(src) for f in fs if f.endswith((".c", ".h")))


def registry(ax0):
    """The text cmake/AxiomRegistry.cmake generates."""
    with open(os.path.join(ax0, "cmake", "registry.c.in"), encoding="utf-8") as f:
        text = f.read()
    names = sorted(os.listdir(os.path.join(ax0, "src", "driver")))
    for prefix, sym, typ, key in (("cmd", "axcmd", "AxCommand", "COMMAND"), ("emit", "axemit", "AxEmitter", "EMITTER")):
        found = [m.group(1) for m in (re.match(prefix + r"_([a-z0-9_]+)\.c$", n) for n in names) if m]
        text = text.replace("@AX_%s_DECLS@" % key, "".join("extern const %s %s_%s;\n" % (typ, sym, n) for n in found))
        text = text.replace("@AX_%s_TABLE@" % key, "".join("    &%s_%s,\n" % (sym, n) for n in found))
    return text


def host_stubs(src):
    """C text with an aborting function for every external function of WINDOWS_ONLY."""
    with open(os.path.join(src, WINDOWS_ONLY), encoding="utf-8") as f:
        names = re.findall(r"^(?!static\b)[A-Za-z_][\w \t*]*?\b(ax_\w+)\([^;]*?\)\s*\{", f.read(), re.M)
    return "#include <stdlib.h>\n" + "".join("void %s(void) { abort(); }\n" % n for n in sorted(set(names)))


def build_axiom0(root):
    ax0 = os.path.join(root, "bootstrap", "axiom0")
    src = os.path.join(ax0, "src")
    reg = registry(ax0)
    h = hashlib.sha256((sys.platform + "3" + reg).encode())
    for p in c_files(src):
        with open(p, "rb") as f:
            h.update(os.path.relpath(p, src).replace("\\", "/").encode() + b"\0" + f.read())
    cache = os.path.join(REPO, "_workspaces", "artifacts", "axiom0-parse")
    exe = os.path.join(cache, "axiom0-" + h.hexdigest()[:16] + (".exe" if os.name == "nt" else ""))
    if os.path.isfile(exe):
        return exe
    cc = shutil.which("clang") or shutil.which("gcc") or shutil.which("cc")
    if not cc:
        raise CannotRun("no C compiler found: install clang or gcc (axiom0 must be built once)")
    os.makedirs(cache, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache, ignore_cleanup_errors=True) as tmp:
        gen = os.path.join(tmp, "registry.c")
        with open(gen, "w", encoding="utf-8") as f:
            f.write(reg)
        out = os.path.join(tmp, os.path.basename(exe))
        args = ["-std=c11", "-D_GNU_SOURCE", "-O1", "-w", "-I" + src, '-DAX_VERSION_STRING="parse-check"', "-o", out, gen]
        args += [p for p in c_files(src) if p.endswith(".c") and (os.name == "nt" or not p.endswith(WINDOWS_ONLY))]
        if os.name != "nt":
            args.append(os.path.join(tmp, "host_stubs.c"))
            with open(args[-1], "w", encoding="utf-8") as f:
                f.write(host_stubs(src))
        rsp = os.path.join(tmp, "args.rsp")
        with open(rsp, "w", encoding="utf-8") as f:
            f.write("\n".join('"%s"' % a.replace("\\", "/").replace('"', '\\"') for a in args))
        r = subprocess.run([cc, "@" + rsp] + ([] if os.name == "nt" else ["-lm"]), capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            raise CannotRun("%s cannot build axiom0:\n%s" % (cc, r.stderr[-2000:]))
        r = subprocess.run([out, "version"], capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            raise CannotRun("the axiom0 built with %s does not start (exit %d): %s" % (cc, r.returncode, r.stderr[-500:]))
        os.replace(out, exe)
    return exe


def main(argv=None):
    ap = argparse.ArgumentParser(description="axiom0 parses the Windows compiler bundle")
    ap.add_argument("--root", default=REPO, help="tree whose compiler/ and std/ are read (default: this repository)")
    ap.add_argument("--axiom0", help="use this axiom0 instead of building one")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    try:
        exe = args.axiom0 or build_axiom0(root)
    except (CannotRun, OSError) as e:
        print("AXIOM0-PARSE CANNOT RUN: %s" % e)
        return 2
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        bundle = os.path.join(tmp, "axiomc_bundle.ax")
        r = subprocess.run([sys.executable, "-c", ASSEMBLE, root, bundle], capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            print("AXIOM0-PARSE FAIL: the compiler bundle cannot be assembled\n" + r.stderr[-1500:])
            return 1
        r = subprocess.run([exe, "inspect", "--emit=ast", "--std-root", os.path.join(root, "std"), bundle],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode != 0 and b"error[" not in r.stderr:
        print("AXIOM0-PARSE CANNOT RUN: axiom0 ended with exit %d and no diagnostic\n%s"
              % (r.returncode, r.stderr.decode("utf-8", "replace")[-1000:]))
        return 2
    if r.returncode != 0:
        print("AXIOM0-PARSE FAIL: frozen axiom0 cannot read the compiler (exit %d); write the line in a form it knows, e.g. "
              "`(a.x) < b.x`\n%s" % (r.returncode, r.stderr.decode("utf-8", "replace")[:3000]))
        return 1
    print("AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle")
    return 0


if __name__ == "__main__":
    sys.exit(main())
