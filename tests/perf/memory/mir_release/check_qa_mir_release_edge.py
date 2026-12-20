#!/usr/bin/env python3
"""QA adversarial checks for T784 (ADR-0064 D3, SPEC-76 AXS-MEM-004/012).

usage: check_qa_mir_release_edge.py <compiler> <repo root> <tmp dir>
"""

import hashlib
import os
import pathlib
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = pathlib.Path(sys.argv[2]).resolve()
TMP = pathlib.Path(sys.argv[3]).resolve()
HERE = pathlib.Path(__file__).resolve().parent
PE_FIXTURE = HERE / "qa_pe_escape_fixture.ax"
CTM_PROBE = HERE / "qa_ctm_cache_edge_probe.ax.in"


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def run_compiler(args, poison=False):
    env = dict(os.environ)
    env.pop("AXIOM_DEBUG_POISON_ARENA", None)
    if poison:
        env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(ROOT), env=env)
    if r.returncode != 0:
        fail("compiler %s (poison=%s) rc=%d\n%s\n%s" % (
            " ".join(args), poison, r.returncode,
            r.stdout.decode("utf-8", "replace")[:400],
            r.stderr.decode("utf-8", "replace")[:400],
        ))
    return r


def check_pe_arena_escape():
    exe_ext = ".exe" if os.name == "nt" else ""
    for opt in ("-O0", "-O1"):
        p_plain = TMP / ("qa_pe_%s_plain%s" % (opt[1:], exe_ext))
        p_poison = TMP / ("qa_pe_%s_poison%s" % (opt[1:], exe_ext))
        run_compiler(["build", opt, "-o", str(p_plain), str(PE_FIXTURE)], poison=False)
        run_compiler(["build", opt, "-o", str(p_poison), str(PE_FIXTURE)], poison=True)
        if sha(p_plain) != sha(p_poison):
            fail("qa_pe_escape_fixture %s differs under AXIOM_DEBUG_POISON_ARENA=1" % opt)
        r = subprocess.run([str(p_poison)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        if r.returncode != 0 or out != "pe_cloned_msg\n":
            fail("qa_pe_escape_fixture %s rc=%d out=%r" % (opt, r.returncode, out))

    # Failing-assert variant: proves MIR_TERM_ASSERT.msg_ptr survives poisoned pe_tmp_arena teardown.
    fail_src = TMP / "qa_pe_assert_fail.ax"
    fail_src.write_text(
        "module qa_pe_assert_fail\n"
        "@intrinsic fn assert(c: bool) {}\n"
        "fn checked_tag(comptime k: i64, x: i64) -> i64 {\n"
        "    assert(x > 0);\n"
        "    x * k + 1\n"
        "}\n"
        "pub fn main() -> i32 {\n"
        "    let v = checked_tag(2, 0);\n"
        "    v as i32\n"
        "}\n",
        encoding="utf-8",
        newline="\n",
    )
    fail_exe = TMP / ("qa_pe_assert_fail%s" % exe_ext)
    run_compiler(["build", "-O1", "-o", str(fail_exe), str(fail_src)], poison=True)
    r = subprocess.run([str(fail_exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 101:
        fail("qa_pe_assert_fail expected rc=101, got rc=%d stderr=%r" % (r.returncode, err))


def check_ctm_cache_edges():
    sys.path.insert(0, str(ROOT / "tests" / "selfhost"))
    import bundle_common as bc

    seeds = ["compiler.driver.ctm_cache", "compiler.kernel.arena"]
    bundle_text = bc.assemble_template_bundle(str(CTM_PROBE), seeds, include_std_sys=False, root=str(ROOT))
    bundle = TMP / "qa_ctm_cache_edge_bundle.ax"
    bundle.write_text(bundle_text, encoding="utf-8", newline="\n")

    exe_ext = ".exe" if os.name == "nt" else ""
    for flag in ("-O0", "-O1"):
        exe = TMP / ("qa_ctm_edge_%s%s" % (flag[1:], exe_ext))
        run_compiler(["build", "--stack-reserve=67108864", flag, "-o", str(exe), str(bundle)], poison=True)
        r = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(ROOT))
        out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        if r.returncode != 0 or out != "QA_CTM_CACHE_EDGE=OK\n":
            fail("qa_ctm_edge %s rc=%d out=%r err=%r" % (flag, r.returncode, out, r.stderr[:400]))


def main():
    os.makedirs(TMP, exist_ok=True)
    check_pe_arena_escape()
    check_ctm_cache_edges()
    print("qa-mir-release-edge checks passed")


if __name__ == "__main__":
    main()
