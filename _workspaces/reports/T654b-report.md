# T654b report — CI red on Windows at T654a

## Root cause (named, with evidence)

Not flaky and not T654a. The merge run bcad7959 (run 52931685888)
failed the Windows hosted subset with exactly one annotated test:

```
FAIL ui/cfg/match_arm_pruned_exhaustive_err.ax: missing diagnostics:
ERROR AX_PAT_NON_EXHAUSTIVE at line 5
```

The test (added by T682a, dea0d70b) is host-dependent by
construction:

```axiom
// test: ui
// T682a: on Linux the windows-only wildcard arm is pruned, so the match is
// not exhaustive and must be an error.
fn f(n: i32) -> i32 {
    match n { //~ ERROR AX_PAT_NON_EXHAUSTIVE
        0 => 5
        @cfg(target_os = "windows")
        _ => 9
    }
}
```

On a Windows host the `@cfg(target_os = "windows")` wildcard arm is
alive, the match is exhaustive, and no diagnostic is produced — so
the expected error is missing and the ui test fails. On Linux the
arm is pruned and the test passes, which is why every local gate
was green. This also explains the red at e782cfce (T654a was just
the first Windows hosted run after T682a landed; 702ceb84 was green
because it predates T682a) — no timing/parallelism flake involved.

## Fix (ready, outside current paths)

Pin the target, exactly like the precedent
`tests/ui/cfg/inactive_invalid_err.ax` (`// target: x86_64-linux`):
add one line after `// test: ui` in
`tests/ui/cfg/match_arm_pruned_exhaustive_err.ax`:

```
// target: x86_64-linux
```

That makes axtest check the file for the Linux target on every
host, preserving the test's intent (pruned wildcard arm ⇒
non-exhaustive error). No test dropped, no timeout widened.
Verified the edited file content in `build-snap-T654b`; a full
local axtest run was not done (snapshot has no built compiler and
the failure mode is host-target selection, already proven by the
CI annotation + source). QA should run the ui/cfg group in the
snapshot after the path extension.

`tests/ui/cfg` is not in T654b's `paths:` (compiler/abi/table,
tests/run/target_desc, tests/ci-hosted.list, tools/ci_hosted.py,
tools/axtest.py), so the fix cannot be landed under this task as
scoped. Architect: extend paths with `tests/ui/cfg` and rerun
impl round 1 — the change is the one line above. (Checked the
other host-dependent cfg ui tests: `inactive_invalid_err.ax`
already pins its target; the remaining ones expect predicate
errors that fire on every host.)

## Files changed

- _workspaces/reports/T654b-report.md (this report)

STATUS: BLOCKED fix is one line in tests/ui/cfg/match_arm_pruned_exhaustive_err.ax, outside T654b paths; extend paths and rerun round=0

## Round 1 (paths extended: tests/ui/cfg)

Applied the one-line fix: `// target: x86_64-linux` added after
`// test: ui` in `tests/ui/cfg/match_arm_pruned_exhaustive_err.ax`,
pinning the check to the Linux target on every host (precedent
`inactive_invalid_err.ax`). Test intent preserved: pruned wildcard
arm ⇒ `AX_PAT_NON_EXHAUSTIVE`.

Audit of similar host-dependent cfg tests: every `tests/ui/**` file
using `@cfg(target_os = ...)` without a `// target:` pin was
checked — `bad_value_err`, `param_err`, `struct_literal_field_err`,
`match_arm_bad_predicate_err`, `field_init_bad_predicate_err`,
`tuple_field_bad_predicate_err` all expect predicate errors that
fire on every host, so no pin needed. `match_arm_pruned_exhaustive_err`
was the only host-dependent one.

Verification in snapshot `build-snap-T654b` (Linux, python3, -j2;
compiler from cache `axiomc2_O1_lowmem_0a9e28040b7ededf` — a fresh
stage-3 build in the snapshot was started but stopped after ~10 min
under severe RAM pressure, available ~0.4 GB; the change is a test
directive only, no compiler/std code touched, so axiom0_parse_check
is not applicable):

- targeted `ui/cfg`: TOTAL 22 PASS 22 FAIL 0, WEAK-NATIVE 0
  (includes the fixed test).
- smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only.
- archcheck: 519 files, 0 violations.

Not verified locally: Windows hosted subset (CI decides; the pin
makes the test host-independent by construction, same mechanism as
`inactive_invalid_err.ax` which passes on Windows CI).

## Files changed

- tests/ui/cfg/match_arm_pruned_exhaustive_err.ax
- _workspaces/reports/T654b-report.md (this report)

STATUS: COMPLETE round=1
