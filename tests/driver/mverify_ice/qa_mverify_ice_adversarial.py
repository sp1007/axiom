import json
import os
import subprocess
import sys
from pathlib import Path


def run_cmd(args, extra_env=None):
    env = os.environ.copy()
    env.pop("AXIOM_DEBUG_FORCE_MVERIFY", None)
    if extra_env:
        env.update(extra_env)
    return subprocess.run(args, capture_output=True, env=env)


def assert_no_bare_panic(stderr_text, label):
    assert "panic: assertion failed" not in stderr_text, (
        f"{label} emitted bare panic:\n{stderr_text}"
    )


def main():
    if len(sys.argv) != 5:
        sys.stderr.write(
            "usage: qa_mverify_ice_adversarial.py <compiler> <tmp_dir> <sample.ax> <sample.mir>\n"
        )
        sys.exit(2)

    compiler = sys.argv[1]
    tmp_dir = Path(sys.argv[2])
    sample_ax = sys.argv[3]
    sample_mir = sys.argv[4]
    tmp_dir.mkdir(parents=True, exist_ok=True)

    fma_msg = "Machine IR verifier: vector fma without the fma feature (must be lowered to std.core.float calls in MIR)"
    vex_msg = "Machine IR verifier: illegal YMM/VEX form or VEX form outside its feature set"

    # 1. inspect --emit=mc on a .mir file (session_emit_mc_mir_text_opt_checked -> <mir>)
    r1 = run_cmd(
        [compiler, "inspect", "--emit=mc", sample_mir],
        {"AXIOM_DEBUG_FORCE_MVERIFY": "<mir>:13"},
    )
    err1 = r1.stderr.decode("utf-8", errors="replace")
    assert r1.returncode == 3, f"case 1 expected exit 3, got {r1.returncode}; stderr:\n{err1}"
    assert_no_bare_panic(err1, "case 1")
    assert len(r1.stdout) == 0, f"case 1 expected empty stdout, got {len(r1.stdout)} bytes"
    assert "error[AX_ICE_INTERNAL]" in err1, f"case 1 missing error[AX_ICE_INTERNAL]:\n{err1}"
    assert "mverify" in err1 and "<mir>" in err1 and "13" in err1 and fma_msg in err1, (
        f"case 1 unexpected stderr:\n{err1}"
    )

    # 2. inspect --emit=mc --json on a .mir file
    r2 = run_cmd(
        [compiler, "inspect", "--emit=mc", "--json", sample_mir],
        {"AXIOM_DEBUG_FORCE_MVERIFY": "<mir>:13"},
    )
    err2 = r2.stderr.decode("utf-8", errors="replace")
    assert r2.returncode == 3, f"case 2 expected exit 3, got {r2.returncode}; stderr:\n{err2}"
    assert_no_bare_panic(err2, "case 2")
    assert len(r2.stdout) == 0, f"case 2 expected empty stdout, got {len(r2.stdout)} bytes"
    doc2 = json.loads(err2)
    d2 = doc2["diagnostics"][0]
    assert d2["code"] == "AX_ICE_INTERNAL", f"case 2 wrong code: {d2}"
    assert d2["severity"] == "error", f"case 2 wrong severity: {d2}"
    assert d2.get("data", {}).get("stage") == "mverify", f"case 2 wrong stage: {d2}"
    assert "<mir>" in d2["message"] and "13" in d2["message"] and fma_msg in d2["message"], (
        f"case 2 bad message: {d2}"
    )

    # 3. build --kind dll with ICE: neither .dll nor .lib may be written
    out_dll = tmp_dir / "ice_dll.dll"
    out_lib = tmp_dir / "ice_dll.lib"
    for p in (out_dll, out_lib):
        if p.exists():
            p.unlink()
    r3 = run_cmd(
        [compiler, "build", "--kind", "dll", "-o", str(out_dll), sample_ax],
        {"AXIOM_DEBUG_FORCE_MVERIFY": "helper:13"},
    )
    err3 = r3.stderr.decode("utf-8", errors="replace")
    assert r3.returncode == 3, f"case 3 expected exit 3, got {r3.returncode}; stderr:\n{err3}"
    assert_no_bare_panic(err3, "case 3")
    assert "error[AX_ICE_INTERNAL]" in err3 and "mverify" in err3 and "helper" in err3 and fma_msg in err3, (
        f"case 3 unexpected stderr:\n{err3}"
    )
    assert not out_dll.exists(), f"case 3 dll must not exist after ICE: {out_dll}"
    assert not out_lib.exists(), f"case 3 implib must not exist after ICE: {out_lib}"

    # 4. build -O1 with X64_VERIFY_ERR_VEX_STATE (12) + --json, plus -O1 control run
    out_o1_ice = tmp_dir / "ice_o1.exe"
    if out_o1_ice.exists():
        out_o1_ice.unlink()
    r4 = run_cmd(
        [compiler, "build", "-O1", "--json", "-o", str(out_o1_ice), sample_ax],
        {"AXIOM_DEBUG_FORCE_MVERIFY": "helper:12"},
    )
    err4 = r4.stderr.decode("utf-8", errors="replace")
    assert r4.returncode == 3, f"case 4 expected exit 3, got {r4.returncode}; stderr:\n{err4}"
    assert_no_bare_panic(err4, "case 4")
    doc4 = json.loads(err4)
    d4 = doc4["diagnostics"][0]
    assert d4["code"] == "AX_ICE_INTERNAL" and d4.get("data", {}).get("stage") == "mverify", f"case 4 bad json: {d4}"
    assert "helper" in d4["message"] and "12" in d4["message"] and vex_msg in d4["message"], (
        f"case 4 bad message: {d4}"
    )
    assert not out_o1_ice.exists(), f"case 4 output file must not exist after ICE: {out_o1_ice}"

    out_o1_ok = tmp_dir / "ok_o1.exe"
    r4b = run_cmd([compiler, "build", "-O1", "-o", str(out_o1_ok), sample_ax])
    assert r4b.returncode == 0, f"case 4b -O1 control build failed: {r4b.stderr.decode('utf-8', errors='replace')}"
    r4c = subprocess.run([str(out_o1_ok)], capture_output=True)
    assert r4c.returncode == 42, f"case 4c -O1 control expected exit 42, got {r4c.returncode}"

    # 5. Malformed AXIOM_DEBUG_FORCE_MVERIFY values are ignored and produce byte-identical .obj
    base_obj = tmp_dir / "base_unset.obj"
    rb = run_cmd([compiler, "build", "--kind", "obj", "-o", str(base_obj), sample_ax])
    assert rb.returncode == 0, f"case 5 base build failed: {rb.stderr.decode('utf-8', errors='replace')}"
    base_bytes = base_obj.read_bytes()

    for idx, bad_val in enumerate(["", "helper:0", "helper:abc", ":13", "helper:", "helper:13x"]):
        cand_obj = tmp_dir / f"malformed_{idx}.obj"
        rc = run_cmd(
            [compiler, "build", "--kind", "obj", "-o", str(cand_obj), sample_ax],
            {"AXIOM_DEBUG_FORCE_MVERIFY": bad_val},
        )
        assert rc.returncode == 0, (
            f"case 5 malformed value {bad_val!r} failed with rc={rc.returncode}: "
            f"{rc.stderr.decode('utf-8', errors='replace')}"
        )
        assert cand_obj.read_bytes() == base_bytes, (
            f"case 5 malformed value {bad_val!r} altered obj bytes"
        )

    print("MVERIFY-ICE-ADVERSARIAL ok")


if __name__ == "__main__":
    main()
