#!/usr/bin/env python3
"""QA (T545): the opt_* / static_items probe templates must run clean under the interpreter's UB detector.

The probe oracles build the probes natively, so an uninitialised read (UB-04) in a template is invisible to them.
This test assembles each probe bundle with its own oracle's assemble function and runs it with `axiomc run --interp`
(the UB detector is always on there). Expected: exit 0, every expected line on stdout, no AX_UNSAFE_INTERP_UB.

`opt_escape` is held to the same standard since T549: optir_verify_contract rejects an oversized pred_count/succ_count
before indexing, so the force_verify_fail rollback test no longer reads uninitialised memory.
"""
from __future__ import annotations

import concurrent.futures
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


def check_probe_output(name: str, mod, exact: set[str], rc: int, ub: bool, out: str) -> tuple[bool, str, str]:
    oks = [ln for ln in out.splitlines() if ln.endswith("=OK") or ln.endswith(": OK") or "ALL-OK" in ln]
    if name == "escape":
        need = ["PROBE_ESCAPE_LATTICE_AND_BARRIERS=OK", "PROBE_INTERPROC_SUMMARIES_AND_SCC=OK", "PROBE_LOOP_AND_DISJOINT_SLOTS=OK"]
        ok = all(n in out for n in need) and rc == 0 and not ub
        line = f"{name}: rc={rc} ub={ub} ok_lines={len(oks)} -> {'ok' if ok else 'BAD'}"
    elif name in exact:
        want = getattr(mod, "EXPECTED_PROBE_STDOUT")
        ok = rc == 0 and not ub and out == want
        line = f"{name}: rc={rc} ub={ub} exact_stdout={out == want} -> {'ok' if ok else 'BAD'}"
    else:
        ok = rc == 0 and not ub and len(oks) >= 3
        line = f"{name}: rc={rc} ub={ub} ok_lines={len(oks)} -> {'ok' if ok else 'BAD'}"
    err_line = f"RESULT {name}: rc={rc} ub={ub} ok_lines={len(oks)} ok={ok}\n"
    return ok, line, err_line


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: qa_t545_strict_interp.py <compiler> <build> <tmp> <root>\n")
        return 2
    compiler = os.path.abspath(sys.argv[1])
    tmp = pathlib.Path(os.path.abspath(sys.argv[3]))
    root = os.path.abspath(sys.argv[4])
    tmp.mkdir(parents=True, exist_ok=True)
    run = pathlib.Path(root) / "tests" / "run"

    # (name, oracle file, template file, assemble style) — ordered heaviest-first for balanced parallel scheduling.
    cases = [
        ("ipa_devirt", "opt_ipa_devirt/opt_ipa_devirt_oracle.py", "opt_ipa_devirt/opt_ipa_devirt_probe.ax.in", "assemble_opt_ipa_devirt_probe"),
        ("loops", "opt_loops/opt_loops_oracle.py", "opt_loops/opt_loops_probe.ax.in", "assemble_opt_loops_probe"),
        ("static_atomic", "static_items/qa_opt_static_atomic_oracle.py", None, "assemble_probe"),
        ("static_summary", "static_items/opt_static_summary_alias_oracle.py", None, "assemble_probe"),
        ("escape", "opt_escape/opt_escape_oracle.py", "opt_escape/opt_escape_probe.ax.in", "assemble_opt_escape_probe"),
        ("slp_vec", "opt_slp_vec/opt_slp_vec_oracle.py", "opt_slp_vec/opt_slp_vec_probe.ax.in", "assemble_opt_slp_vec_probe"),
        ("loop_vec", "opt_loop_vec/opt_loop_vec_oracle.py", "opt_loop_vec/opt_loop_vec_probe.ax.in", "assemble_opt_loop_vec_probe"),
        ("alias", "opt_alias/opt_alias_oracle.py", "opt_alias/opt_alias_probe.ax.in", "assemble_opt_alias_probe"),
        ("scalar", "opt_scalar/opt_scalar_oracle.py", "opt_scalar/opt_scalar_probe.ax.in", "assemble_opt_scalar_probe"),
        # T549: remaining probe templates (exact stdout compared with the oracle's EXPECTED_PROBE_STDOUT)
        ("bce", "opt_bce/opt_bce_oracle.py", "opt_bce/opt_bce_probe.ax.in", "assemble_opt_bce_probe"),
        ("lto", "opt_lto/opt_lto_oracle.py", "opt_lto/opt_lto_probe.ax.in", "assemble_opt_lto_probe"),
        ("passmgr", "opt_passmgr/passmgr_verify_each_oracle.py", "opt_passmgr/passmgr_contract_probe.ax.in", "assemble_passmgr_contract_probe"),
        ("pgo_gc", "opt_pgo_gc/opt_pgo_gc_oracle.py", "opt_pgo_gc/opt_pgo_gc_probe.ax.in", "assemble_opt_pgo_gc_probe"),
    ]
    exact = {"bce", "ipa_devirt", "lto", "passmgr", "pgo_gc", "static_summary"}
    only = os.environ.get("QA_T545_ONLY")
    # argv[5] (optional): comma-separated case names to run; default = 7 original T545 cases + ipa_devirt + static_summary.
    default_group = {
        "alias",
        "loops",
        "loop_vec",
        "scalar",
        "slp_vec",
        "static_atomic",
        "escape",
        "ipa_devirt",
        "static_summary",
    }
    selected = set(sys.argv[5].split(",")) if len(sys.argv) > 5 else default_group
    chosen = []
    for name, oracle, template, fn in cases:
        if only and name != only:
            continue
        if name not in selected:
            continue
        mod = load(run / oracle)
        src = getattr(mod, fn)(root) if template is None else getattr(mod, fn)(root, run / template)
        bundle = tmp / f"strict_{name}.ax"
        bundle.write_text(src, encoding="utf-8", newline="\n")
        chosen.append((name, mod, bundle))

    def run_one(item: tuple[str, object, pathlib.Path]) -> tuple[bool, str, str, str]:
        name, mod, bundle = item
        p = subprocess.run([compiler, "run", "--interp", "--step-limit", "0", str(bundle)], capture_output=True, timeout=3300, cwd=root)
        out = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        err = p.stderr.decode("utf-8", "replace")
        (tmp / f"strict_{name}.err").write_text(err, encoding="utf-8", newline="\n")
        ub = "AX_UNSAFE_INTERP_UB" in err or "AX_UNSAFE_INTERP_UB" in out
        ok, line, err_line = check_probe_output(name, mod, exact, p.returncode, ub, out)
        detail = "" if ok else f"--- {name} stdout ---\n{out[-2000:]}\n--- stderr ---\n{err[-3000:]}\n"
        return ok, line, err_line, detail

    workers = min(4, max(1, len(chosen)))
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for ok, line, err_line, detail in pool.map(run_one, chosen):
            print(line)
            sys.stderr.write(err_line)
            if not ok:
                bad += 1
                sys.stderr.write(detail)
    if bad:
        return 1
    print("QA-T545-STRICT-INTERP-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
