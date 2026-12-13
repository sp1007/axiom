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


def main():
    if len(sys.argv) != 4:
        sys.stderr.write("usage: check_mverify_ice.py <compiler> <tmp_dir> <sample.ax>\n")
        sys.exit(2)

    compiler = sys.argv[1]
    tmp_dir = Path(sys.argv[2])
    sample = sys.argv[3]
    tmp_dir.mkdir(parents=True, exist_ok=True)

    fma_msg = "Machine IR verifier: vector fma without the fma feature (must be lowered to std.core.float calls in MIR)"
    mem_msg = "Machine IR verifier: illegal instruction form (mem, mem)"

    # 1. build .exe with injected X64_VERIFY_ERR_FMA_NO_FMA3 (13) on `helper`
    out_exe = tmp_dir / "ice_fma.exe"
    if out_exe.exists():
        out_exe.unlink()
    r1 = run_cmd([compiler, "build", "-o", str(out_exe), sample], {"AXIOM_DEBUG_FORCE_MVERIFY": "helper:13"})
    err1 = r1.stderr.decode("utf-8", errors="replace")
    assert r1.returncode == 3, f"case 1 expected exit 3, got {r1.returncode}; stderr:\n{err1}"
    assert "error[AX_ICE_INTERNAL]" in err1, f"case 1 missing error[AX_ICE_INTERNAL]:\n{err1}"
    assert "mverify" in err1, f"case 1 missing mverify:\n{err1}"
    assert "helper" in err1, f"case 1 missing fn name 'helper':\n{err1}"
    assert "13" in err1, f"case 1 missing numeric code 13:\n{err1}"
    assert fma_msg in err1, f"case 1 missing verifier message:\n{err1}"
    assert not out_exe.exists(), f"case 1 output file must not exist after ICE: {out_exe}"

    # 2. build --kind obj --json with injected X64_VERIFY_ERR_FMA_NO_FMA3 (13) on `helper`
    out_obj = tmp_dir / "ice_fma.obj"
    if out_obj.exists():
        out_obj.unlink()
    r2 = run_cmd(
        [compiler, "build", "--kind", "obj", "--json", "-o", str(out_obj), sample],
        {"AXIOM_DEBUG_FORCE_MVERIFY": "helper:13"},
    )
    err2 = r2.stderr.decode("utf-8", errors="replace")
    assert r2.returncode == 3, f"case 2 expected exit 3, got {r2.returncode}; stderr:\n{err2}"
    doc2 = json.loads(err2)
    diags2 = doc2.get("diagnostics", [])
    assert len(diags2) >= 1, f"case 2 expected at least 1 diagnostic:\n{err2}"
    d2 = diags2[0]
    assert d2.get("code") == "AX_ICE_INTERNAL", f"case 2 wrong code: {d2}"
    assert d2.get("severity") == "error", f"case 2 wrong severity: {d2}"
    assert d2.get("data", {}).get("stage") == "mverify", f"case 2 wrong data.stage: {d2}"
    msg2 = d2.get("message", "")
    assert "helper" in msg2 and "13" in msg2 and fma_msg in msg2, f"case 2 bad message: {msg2}"
    assert not out_obj.exists(), f"case 2 output file must not exist after ICE: {out_obj}"

    # 3. build .exe with injected X64_VERIFY_ERR_MEM_MEM (4) on `main`
    out_exe3 = tmp_dir / "ice_mem.exe"
    if out_exe3.exists():
        out_exe3.unlink()
    r3 = run_cmd([compiler, "build", "-o", str(out_exe3), sample], {"AXIOM_DEBUG_FORCE_MVERIFY": "main:4"})
    err3 = r3.stderr.decode("utf-8", errors="replace")
    assert r3.returncode == 3, f"case 3 expected exit 3, got {r3.returncode}; stderr:\n{err3}"
    assert "error[AX_ICE_INTERNAL]" in err3, f"case 3 missing error[AX_ICE_INTERNAL]:\n{err3}"
    assert "mverify" in err3, f"case 3 missing mverify:\n{err3}"
    assert "main" in err3, f"case 3 missing fn name 'main':\n{err3}"
    assert "4" in err3, f"case 3 missing numeric code 4:\n{err3}"
    assert mem_msg in err3, f"case 3 missing verifier message:\n{err3}"
    assert not out_exe3.exists(), f"case 3 output file must not exist after ICE: {out_exe3}"

    # 4. inspect --emit=mc with injected X64_VERIFY_ERR_FMA_NO_FMA3 (13) on `helper`
    r4 = run_cmd([compiler, "inspect", "--emit=mc", sample], {"AXIOM_DEBUG_FORCE_MVERIFY": "helper:13"})
    err4 = r4.stderr.decode("utf-8", errors="replace")
    assert r4.returncode == 3, f"case 4 expected exit 3, got {r4.returncode}; stderr:\n{err4}"
    assert "error[AX_ICE_INTERNAL]" in err4 and "mverify" in err4 and "helper" in err4 and fma_msg in err4, (
        f"case 4 unexpected stderr:\n{err4}"
    )

    # 5. inspect --emit=obj --json with injected X64_VERIFY_ERR_FMA_NO_FMA3 (13) on `helper`
    r5 = run_cmd([compiler, "inspect", "--emit=obj", "--json", sample], {"AXIOM_DEBUG_FORCE_MVERIFY": "helper:13"})
    err5 = r5.stderr.decode("utf-8", errors="replace")
    assert r5.returncode == 3, f"case 5 expected exit 3, got {r5.returncode}; stderr:\n{err5}"
    assert len(r5.stdout) == 0, f"case 5 expected empty stdout on ICE, got {len(r5.stdout)} bytes"
    doc5 = json.loads(err5)
    d5 = doc5["diagnostics"][0]
    assert d5["code"] == "AX_ICE_INTERNAL" and d5["data"].get("stage") == "mverify", f"case 5 bad json: {d5}"

    # 6. Control: unset env var and non-matching fn name produce identical .obj and working .exe
    ok_unset = tmp_dir / "ok_unset.obj"
    ok_other = tmp_dir / "ok_other.obj"
    r6a = run_cmd([compiler, "build", "--kind", "obj", "-o", str(ok_unset), sample])
    assert r6a.returncode == 0, f"case 6a failed: {r6a.stderr.decode('utf-8', errors='replace')}"
    r6b = run_cmd(
        [compiler, "build", "--kind", "obj", "-o", str(ok_other), sample],
        {"AXIOM_DEBUG_FORCE_MVERIFY": "nonexistent_fn:13"},
    )
    assert r6b.returncode == 0, f"case 6b failed: {r6b.stderr.decode('utf-8', errors='replace')}"
    assert ok_unset.read_bytes() == ok_other.read_bytes(), "case 6 non-matching injection altered obj bytes"

    ok_exe = tmp_dir / "ok.exe"
    r6c = run_cmd([compiler, "build", "-o", str(ok_exe), sample])
    assert r6c.returncode == 0, f"case 6c failed: {r6c.stderr.decode('utf-8', errors='replace')}"
    r6d = subprocess.run([str(ok_exe)], capture_output=True)
    assert r6d.returncode == 42, f"case 6d expected exit 42, got {r6d.returncode}"

    print("MVERIFY-ICE ok")


if __name__ == "__main__":
    main()
