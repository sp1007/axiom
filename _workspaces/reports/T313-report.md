# T313 — Phase P13 gate (impl round 0)

## Summary

P13 itself certifies clean on this Linux host; the gate is BLOCKED only on the
acceptance line "full suite green", which cannot be met on this host today for
reasons outside P13 and outside this task's paths. No bar was lowered.

## Evidence

- HEAD `3d5d7114`, snapshot `build-snap-T313`, compiler built `--stage 3`:
  `FIXED-POINT (O1) OK` sha256 `f9e61fe18c6b13d8…`, 7,991,808 bytes, stage
  peaks ~857 MB.
- All 65 `depends` verified in `_workspaces/tasks/done/`.
- P13 conformance (`--no-cache -j 2`, baseline file applied):
  `TOTAL 204 PASS 142 FAIL 0 SKIP 62 XFAIL 0`, `BASELINE OK`, `WEAK-NATIVE 0`.
  Per-epic table and index in `tests/conformance/p13/README.md`; phase review
  in `_workspaces/reports/phase-P13-review.md` (with `## Tóm tắt`).
- One real failure found and fixed in-paths: `freestanding_fw.test` oracle
  built `@at` pinned sections for the host default target; `x86_64-linux`
  rejects pins, so on Linux it failed 5 checks. The oracle now pins
  `--target x86_64-windows` (pinned sections are a PE/COFF property) and
  passes on every host. Before: `TOTAL 204 PASS 141 FAIL 1 SKIP 62`.
- Mutation spot-proof: `kernel_profile_boot.ax` `exit: 59` → `60` in snapshot
  → `TOTAL 3 PASS 0 FAIL 3`, restored byte-identically.
- `reqcov.py --phase P13-low-level-systems-unsafe-frees`: 443 requirements,
  only `REQ-SEC-123` (this gate) not done. `reqcov.py --strict`: gaps 0,
  `COVERAGE OK`. `harness_check.py`: `HARNESS OK`.
  `tools/archcheck.py`: 511 files, 0 violations.

## Blocked

Acceptance requires the full suite green (Tier-2 `--no-cache` incl.
`tests/selfhost/**` at a phase gate, per `fullrun.py plan --full`; a sweep is
also overdue: 95 accepted tasks since the last one). On this Linux host the
full suite is known not green, from recent QA gates that reproduced each
failure with the pre-task compiler (pre-existing, not P13 regressions):

- diag bundle native legs `qa_diag_codes/emitter/format_json`
  (`@link("kernel32")` unsupported on Linux) — T531 QA.
- PE/COFF ids `fixed_addr_coff_link`, `pinned_zero_with_others`,
  `link_hygiene`, `qa_pe_headers_and_linker_diff`, `qa_pe_local_symbols` —
  T532 QA.
- `perf/own_scaling/own_scaling.test` ratio ~10x vs limit 8.00, consistent
  at `-j 1` — T799u QA.
- Windows CI hosted subset (step 12) red on runs #319/#320 (bootstrap green);
  failing test not readable from outside, predates P13 closing tasks.

Classifying these needs `tests/windows-only.list` / baseline edits or compiler
fixes — all outside T313 paths (`tests/conformance/p13`,
`_workspaces/reports/phase-P13-review.md`). A Tier-1 sweep (5,154 ids) was
started in the snapshot and stopped once the blocked outcome was certain;
enumerating every failure would take hours and change nothing.

## Follow-ups (proposed child tasks for the architect)

1. Gate-classification task (qa, priority <10): windows-only entries with
   lifting tasks for the diag-bundle and PE/COFF ids above, so Linux taskgate
   is green outside baseline.
2. `own_scaling` investigation task (semantics/backend): ratio ~10x vs 8.00.
3. CI hosted-subset triage from the run #320 `ci-logs` artifact.
4. Then re-run T313: Tier-2 full `--no-cache` sweep + memgate, accept.

## Files changed

- tests/conformance/p13/e13_6_fixed_addr/freestanding_fw_oracle.py
- tests/conformance/p13/README.md
- _workspaces/reports/phase-P13-review.md
- _workspaces/reports/T313-report.md

STATUS: BLOCKED full suite not green on Linux host (pre-existing unclassified diag/PE/perf failures + Windows CI subset red); P13 conformance itself 142/142 PASS
