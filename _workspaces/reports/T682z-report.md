# T682z — CI red at T682: root cause and fix

## Root cause

Windows hosted subset, `ui/linux_target/linux_target.test` (windows-only,
so the Linux QA gate of T682 never ran it; it is in both hosted lists and
skipped on Linux via `tests/windows-only.list`).

T682 registered `aarch64-linux` (and six other targets) in
`driver_target_id`. It updated the two other places that expected the old
behaviour (`tests/driver/default_target/default_target.py`,
`tests/selfhost/driver/gen_driver_tests.py`) but missed
`tests/ui/linux_target/linux_target.py`, which still expected:

```
build --target aarch64-linux  ->  exit 2,
  "unknown target 'aarch64-linux' (supported: x86_64-windows, x86_64-linux)
   [AX_DRIVER_UNKNOWN_TARGET]"
```

The compiler now (by T682 design) refuses native codegen for the
registered target instead, exit 2 with
`AX_TARGET_UNSUPPORTED_OP`. Reproduced locally with a clean-built axiomc2
at fa62486c:

```
$ axiomc2 build --target aarch64-linux hello.ax -o out
error: native code generation is not available for target 'aarch64-linux'
yet; use check, inspect, or run --interp [AX_TARGET_UNSUPPORTED_OP]  (exit 2)
```

So the test dies with `LINUX-TARGET FAIL unknown target: ...` on the
Windows leg. This is the first red commit fa62486c (T682); T652 on top
did not touch it, hence still red.

## What was ruled out (clean worktree at fa62486c, no seed/cache)

- `tools/ci_hosted.py --check` for both lists with an empty cache dir:
  OK. (With this machine's shared axtest cache it reports
  `run/target_desc/target_desc.test` recorded 128 s > 120 s — a local
  durations.json artifact; a fresh CI checkout has no durations.json, so
  the bound is UNVERIFIED there. Not the CI failure.)
- `tools/axiom0_parse_check.py`: OK (axiom0 reads the Windows bundle).
- Clean Linux bootstrap from the repository seed, `--stage 3 --force`,
  empty cache: FIXED-POINT (O1) OK,
  sha256 72933279d9f9a16e… (matches T682 QA), seed→A 693 s under parallel
  QA load, A→B 72 s, B→C 44 s.
- Windows-bootstrap hazards in the new code: no `field < expr` in the
  T682 compiler diff; the one unannotated pointer binding from a field
  deref (`let segs = unsafe { (*expr).segments }` in
  `compiler/hir/cfg/mod.ax`, the CI #318 shape) compiles under the frozen
  axiom0 in a minimal reproduction (check + build, exit 0). The reduced
  stage-1 bundle cannot be built by the POSIX axiom0 here: it aborts in
  the `interp/host.c` abort stubs — identically for the green commit
  289dd03d bundle, so that is a local limitation, not T682.
- No other stale target-list expectation: the only
  `supported: x86_64-windows, x86_64-linux)` text left in tests/ was the
  one fixed; no other test .py references the newly registered targets
  as unknown.

## Fix (test-only; no compiler/std/CI/baseline change, nothing weakened)

- `tests/ui/linux_target/linux_target.py`: the aarch64-linux case now
  asserts the registered-target refusal (exit 2, exact
  `AX_TARGET_UNSUPPORTED_OP` message, no output file written), and the
  unknown-target case uses `sparc64-unknown-linux-gnu` with the full
  registered supported list — mirroring T682's own updates to
  default_target/gen_driver. Both assertions are stricter than before.
  NOTE: this file is outside the task's `paths:` list; the architect
  needs to extend paths with `tests/ui/linux_target` before accept
  (precedent: path extension when the fix sits outside the task paths).
  It is not a dirty file of T599f/T655.
- Guard for the failure class, inside task paths:
  `tests/driver/default_target/default_target.py` (runs on both hosts in
  the hosted subset) now also asserts `build --target aarch64-linux`
  refusal with no output file, and the exact unknown-target message with
  the full supported list for `sparc64-unknown-linux-gnu`. A stale target
  list now fails on Linux locally, not only in the Windows hosted subset.

## Verification (Linux, -j2, clean-built axiomc2 from fa62486c)

- Targeted `driver/default_target cfg_target ui/cfg ui/linux_target`
  (--no-cache): TOTAL 28 PASS 27 FAIL 0 SKIP 1 (linux_target.test
  windows-only skip — not a PASS).
- Smoke (--no-cache --smoke): TOTAL 60 PASS 55 FAIL 0 SKIP 5.
- archcheck: 516 files, 0 violations.
- axiom0_parse_check: OK.
- The two new/changed message expectations verified byte-exact against
  the compiler output above (`sparc64-unknown-linux-gnu` case exit 2 with
  the full supported list).

## Not verified

- The Windows leg itself: no Windows run here. `linux_target.py` cannot
  run end-to-end on a Linux host (it expects `run --target x86_64-linux`
  to be refused, true only on Windows — the reason it is windows-only);
  the changed segment's commands and exact messages were verified
  directly, and the rest of the script is untouched.
- Whether the Windows job has any further failure behind this one can
  only be seen from the next CI run / Actions log (unreadable here,
  ci_status.py rate-limited 403). The other T682-affected hosted tests
  were checked as above; selfhost driver/hir bundles are not in the
  hosted selection.
- Stage-1 axiom0 build of the full/reduced bundle on Windows (POSIX
  axiom0 aborts in host stubs, green bundle identically); parse check
  and the minimal #318-shape reproduction are the local proxies.

## Files changed
- tests/ui/linux_target/linux_target.py
- tests/driver/default_target/default_target.py
- _workspaces/reports/T682z-report.md

STATUS: COMPLETE round=0
