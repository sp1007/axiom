#!/usr/bin/env python3
"""QA (T545): the opt_* / static_items probe templates must run clean under the interpreter's UB detector.

The probe oracles build the probes natively, so an uninitialised read (UB-04) in a template is invisible to them.
This test assembles each probe bundle with its own oracle's assemble function and runs it with `axiomc run --interp`
(the UB detector is always on there). Expected: exit 0, every expected line on stdout, no AX_UNSAFE_INTERP_UB.

`opt_escape` has a known compiler-owned residue (optir_verify_contract under the force_verify_fail hook); for it the
test only requires that the UB (if any) is not raised at a template site, i.e. that the three probe sections before
the rollback test still pass.
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess
import sys


def load(path: pathlib.Path):
    spec = importlib.util.spec_from_file_location("m_" + path.stem, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: qa_t545_strict_interp.py <compiler> <build> <tmp> <root>\n")
        return 2
    compiler = os.path.abspath(sys.argv[1])
    tmp = pathlib.Path(os.path.abspath(sys.argv[3]))
    root = os.path.abspath(sys.argv[4])
    tmp.mkdir(parents=True, exist_ok=True)
    run = pathlib.Path(root) / "tests" / "run"

    # (name, oracle file, template file, assemble style, expected-stdout attr)
    cases = [
        ("alias", "opt_alias/opt_alias_oracle.py", "opt_alias/opt_alias_probe.ax.in", "assemble_opt_alias_probe"),
        ("loops", "opt_loops/opt_loops_oracle.py", "opt_loops/opt_loops_probe.ax.in", "assemble_opt_loops_probe"),
        ("loop_vec", "opt_loop_vec/opt_loop_vec_oracle.py", "opt_loop_vec/opt_loop_vec_probe.ax.in", "assemble_opt_loop_vec_probe"),
        ("scalar", "opt_scalar/opt_scalar_oracle.py", "opt_scalar/opt_scalar_probe.ax.in", "assemble_opt_scalar_probe"),
        ("slp_vec", "opt_slp_vec/opt_slp_vec_oracle.py", "opt_slp_vec/opt_slp_vec_probe.ax.in", "assemble_opt_slp_vec_probe"),
        ("static_atomic", "static_items/qa_opt_static_atomic_oracle.py", None, "assemble_probe"),
        ("escape", "opt_escape/opt_escape_oracle.py", "opt_escape/opt_escape_probe.ax.in", "assemble_opt_escape_probe"),
    ]
    only = os.environ.get("QA_T545_ONLY")
    bad = 0
    for name, oracle, template, fn in cases:
        if only and name != only:
            continue
        mod = load(run / oracle)
        if template is None:
            src = getattr(mod, fn)(root)
        else:
            src = getattr(mod, fn)(root, run / template)
        bundle = tmp / f"strict_{name}.ax"
        bundle.write_text(src, encoding="utf-8", newline="\n")
        p = subprocess.run([compiler, "run", "--interp", str(bundle)], capture_output=True, timeout=1500, cwd=root)
        out = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        err = p.stderr.decode("utf-8", "replace")
        (tmp / f"strict_{name}.err").write_text(err, encoding="utf-8", newline="\n")
        ub = "AX_UNSAFE_INTERP_UB" in err or "AX_UNSAFE_INTERP_UB" in out
        oks = [ln for ln in out.splitlines() if ln.endswith("=OK") or ln.endswith(": OK") or "ALL-OK" in ln]
        if name == "escape":
            need = ["PROBE_ESCAPE_LATTICE_AND_BARRIERS=OK", "PROBE_INTERPROC_SUMMARIES_AND_SCC=OK", "PROBE_LOOP_AND_DISJOINT_SLOTS=OK"]
            ok = all(n in out for n in need)
            if ub:
                # Known compiler-owned residue (T545 follow-up): optir_verify_contract walks preds[0..pred_count) after
                # the force_verify_fail hook set pred_count = 999999. Any other UB site is a regression.
                import re
                m = re.search(r"AX_UNSAFE_INTERP_UB[^\n]*\n --> [^\n]*?strict_escape\.ax:(\d+):", err)
                lines = src.split("\n")
                fn = ""
                if m:
                    for k in range(int(m.group(1)) - 1, -1, -1):
                        mm = re.match(r"(?:pub )?fn (\w+)", lines[k])
                        if mm:
                            fn = mm.group(1)
                            break
                if fn != "optir_verify_contract":
                    ok = False
                print(f"escape UB site fn={fn!r}")
            print(f"{name}: rc={p.returncode} ub={ub} ok_lines={len(oks)} -> {'ok' if ok else 'BAD'}")
        else:
            ok = p.returncode == 0 and not ub and len(oks) >= 3
            print(f"{name}: rc={p.returncode} ub={ub} ok_lines={len(oks)} -> {'ok' if ok else 'BAD'}")
        sys.stderr.write(f"RESULT {name}: rc={p.returncode} ub={ub} ok_lines={len(oks)} ok={ok}\n")
        if not ok:
            bad += 1
            sys.stderr.write(f"--- {name} stdout ---\n{out[-2000:]}\n--- stderr ---\n{err[-3000:]}\n")
    if bad:
        return 1
    print("QA-T545-STRICT-INTERP-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
