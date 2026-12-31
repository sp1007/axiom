# T654b QA — round 1

Gate in snapshot `build-snap-T654b` on branch `muse`, Linux,
`python3`, `-j 2`, compiler from cache
`axiomc2_O1_lowmem_0a9e28040b7ededf` (the change is one test
directive line; no compiler/std code touched).

## Evidence

- Root cause verified against source: the test expects
  `AX_PAT_NON_EXHAUSTIVE` because the `@cfg(target_os = "windows")`
  wildcard arm is pruned for a Linux target. Without a target pin,
  a Windows host keeps the arm, the match is exhaustive, and the
  expected diagnostic is missing — exactly the annotated CI
  failure. The fix adds `// target: x86_64-linux`, pinning the
  check to the Linux target on every host, preserving intent.
- Audit repeated independently: every `tests/ui/**` file using
  `@cfg(target_os = ...)` without a `// target:` pin
  (`bad_value_err`, `param_err`, `struct_literal_field_err`,
  `match_arm_bad_predicate_err`, `field_init_bad_predicate_err`,
  `tuple_field_bad_predicate_err`) expects
  `AX_NAME_INVALID_CFG_PREDICATE`, which fires on every host.
  `match_arm_pruned_exhaustive_err` was the only host-dependent
  one; `inactive_invalid_err` already pins its target.
- `taskctl changes T654b`: exit 0; stages exactly the report and
  `tests/ui/cfg/match_arm_pruned_exhaustive_err.ax`, inside the
  extended paths.
- Targeted `ui/cfg` (`--no-cache`): TOTAL 22 PASS 22 FAIL 0
  SKIP 0, WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only (not counted
  as PASS), WEAK-NATIVE 0.
- Taskgate: exit 0, TOTAL 58 PASS 58 FAIL 0 SKIP 0, BASELINE OK,
  WEAK-NATIVE 0, archcheck clean inside the gate. (Taskgate did
  not run memgate itself because the change set touches neither
  `compiler/` nor `std/`; memgate was run separately below.)
- Memgate `--corpus small`: PASS, all 5 workloads within caps.
- Archcheck standalone: 519 files scanned, 0 violations.
- Harness: 3 pre-existing problems not caused by this change set
  (`T559y`/`T559z` missing Acceptance sections,
  `core.hooksPath=/dev/null` in this VM).

## Mutation check

In the snapshot only, the pin was mutated
`x86_64-linux` → `x86_64-windows` and the single test rerun with
`--no-cache`: FAIL with `missing diagnostics: ERROR
AX_PAT_NON_EXHAUSTIVE` — the exact Windows CI failure mode. The
file was restored byte-identical (sha256
`b8311b4a36c7062f757e2be0ad25f41121c585f68f66e84ce4d8e0f200abc4f4`,
matching the main-tree file) and the test passed again 1/1.

## Not verified locally

Windows hosted subset / CI itself: no Windows host here. The pin
makes the test host-independent by construction, the same
mechanism as `inactive_invalid_err.ax`; CI after push decides.

VERDICT: PASS round=1
