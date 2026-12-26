#!/usr/bin/env python3
"""T794: the compiler built from the REDUCED stage-1 bundle must do a whole compiler build like the complete one.

Usage: check_reduced_compiler.py <compiler> <tmp> <root>

<compiler> is the complete self-hosted compiler of the same sources. It builds the reduced bundle (this stands in for
the axiom0 build, which needs 3.4 GB and many minutes); the reduced compiler then builds the complete bundle and the
stage-0 smoke set and must produce byte-identical executables. A function needed by `build`/`check` that is listed in
tests/perf/memory/stage1_stubs.txt ends with exit 97; a module left out of the bundle fails the build.
"""

import os
import sys

compiler, tmp, root = (os.path.abspath(p) for p in sys.argv[1:4])
sys.path.insert(0, os.path.join(root, "tools"))
import bootstrap  # noqa: E402

if os.path.basename(compiler).lower().startswith("axiom0"):
    print("T794 reduced compiler OK (skipped: needs the self-hosted compiler)")
    sys.exit(0)

std = os.path.join(root, "std")
env = bootstrap.clean_bootstrap_env()


def build(producer, source, out_exe, opt="O1"):
    # --time-passes like the real stage builds: the timing report must not be among the stubs.
    r = bootstrap.run_stage_build("t794", producer, source, out_exe, std, bootstrap.DEFAULT_STACK_RESERVE, opt, True,
                                  os.path.dirname(out_exe), env)
    if r["rc"] != 0 or not os.path.isfile(out_exe):
        print("FAIL: %s cannot build %s (rc=%d)\n%s" % (producer, source, r["rc"], r["stderr"][-4000:]))
        if r["rc"] == bootstrap.STAGE1_STUB_EXIT:
            stubbed = bootstrap.reduce_bundle(full, stubs)[1]
            for line in r["stderr"].splitlines():
                if bootstrap.STAGE1_STUB_MARKER in line:
                    print("FAIL: reached stub of %s" % stubbed[int(line.rsplit("#", 1)[1])])
        sys.exit(1)


def write(name, text):
    path = os.path.join(tmp, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text.encode("utf-8"))
    return path


def same(a, b, what):
    if not bootstrap.files_byte_identical(a, b):
        print("FAIL: %s differs: %s vs %s" % (what, bootstrap.sha256_file(a), bootstrap.sha256_file(b)))
        sys.exit(1)


full = bootstrap.load_bundle_text(root)
stubs = bootstrap.load_stage1_stubs(root)
reduced, stubbed = bootstrap.reduce_bundle(full, stubs)
if not stubbed:
    print("FAIL: nothing is stubbed")
    sys.exit(1)

reduced_exe = os.path.join(tmp, "reduced", "axiomc1.exe")
build(compiler, write("reduced/axiomc_stage1_bundle.ax", reduced), reduced_exe)

full_src = write("full/axiomc_bundle.ax", full)
by_full = os.path.join(tmp, "full", "axiomc2.exe")
by_reduced = os.path.join(tmp, "full", "by_reduced.exe")
build(reduced_exe, full_src, by_reduced)
# Avoid rebuilding the full compiler when the supplied `compiler` is already byte-identical to `by_reduced`.
if not bootstrap.files_byte_identical(compiler, by_reduced):
    build(compiler, full_src, by_full)
    same(by_full, by_reduced, "the compiler built by the reduced compiler")

for i, rel in enumerate(bootstrap.STAGE0_SMOKE_SET):
    for opt in ("O0", "O1"):
        a = os.path.join(tmp, "smoke", "full_%d_%s.exe" % (i, opt))
        b = os.path.join(tmp, "smoke", "reduced_%d_%s.exe" % (i, opt))
        os.makedirs(os.path.dirname(a), exist_ok=True)
        build(compiler, os.path.join(root, *rel.split("/")), a, opt)
        build(reduced_exe, os.path.join(root, *rel.split("/")), b, opt)
        same(a, b, "%s -%s" % (rel, opt))

print("T794 reduced compiler OK (%d functions stubbed, self-build byte-identical)" % len(stubbed))
