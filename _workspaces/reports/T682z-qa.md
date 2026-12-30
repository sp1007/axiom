# T682z QA round 0 (ci_fix priority 0, HEAD 1bb2d1a3, branch muse)

## Scope checked

Change set is exactly 2 test files, no compiler/std/CI/baseline change:
`tests/driver/default_target/default_target.py` (+18) and
`tests/ui/linux_target/linux_target.py` (+16/-2). Root-cause chain confirmed:
`ui/linux_target/linux_target.test` is in `tests/windows-only.list:1138`
(skipped on Linux) and selected into the Windows hosted subset via
`group: ui` in `tests/ci-hosted.list` (`ci_hosted.py --dry-run` lists it, and
`driver/default_target/default_target.test` too); T682 registered
`aarch64-linux`, so the old expectation
`unknown target 'aarch64-linux' (supported: x86_64-windows, x86_64-linux)
[AX_DRIVER_UNKNOWN_TARGET]` is stale. No stale
`supported: x86_64-windows, x86_64-linux)` text remains in tests/compiler/std.

## Snapshot note (contamination, not T682z)

`taskctl snapshot T682z` pulled in 12 unlisted dirty files under T682z paths
belonging to T599f/T655 (waiting accept), so bundle regen failed with
`KeyError: 'compiler.target.isa'` (T655's `gen_driver_tests.py` without its
new `compiler/target/isa/`). Inside the disposable snapshot only, those
contaminated files were restored to HEAD, leaving exactly the 2 T682z test
files on clean HEAD 1bb2d1a3; bundle regen then succeeded
(47 generators, 164 files). Main tree untouched.

Compiler used: cached `axiomc2_O1_2dafa363c789d76f`, whose recorded
`bundle_sha256` a830d9f6… exactly matches the snapshot's clean compiler
bundle; binary sha256 72933279d9f9a16e… (same as impl report). A fresh
stage-3 build in the snapshot was started but stopped while it waited for
memory (available RAM ~0.5 GB vs ~5 GB stage peak); the change is test-only,
so the exact-inputs cached compiler is the same compiler HEAD would build.

## Independent reproduction (direct, snapshot compiler)

- `build --target aarch64-linux hello.ax -o out`: exit 2,
  `error: native code generation is not available for target 'aarch64-linux'
  yet; use check, inspect, or run --interp [AX_TARGET_UNSUPPORTED_OP]`,
  no `out`/`out.exe` written. Old expectation is therefore false on any host.
- `build --target sparc64-unknown-linux-gnu`: exit 2, exact
  `unknown target 'sparc64-unknown-linux-gnu' (supported: x86_64-windows,
  x86_64-linux, aarch64-linux, aarch64-macos, aarch64-android,
  aarch64-windows, wasm32, riscv64-linux) [AX_DRIVER_UNKNOWN_TARGET]`,
  no output file.
- Every name in the supported list verified registered: x86_64-windows and
  x86_64-linux build OK (exit 0); aarch64-macos, aarch64-android,
  aarch64-windows, wasm32, riscv64-linux each exit 2 with
  `AX_TARGET_UNSUPPORTED_OP` and no output file. The list is accurate in
  both directions, not just copied from the compiler message.

## No weakening

- linux_target.py: the single old case became two stricter cases —
  aarch64-linux refusal (exit 2 + exact phrase + `AX_TARGET_UNSUPPORTED_OP`
  + no output file, `cases += 1` extra) and unknown-target with the full
  registered list byte-exact. Nothing else in the script changed.
- default_target.py guard (runs on both hosts): adds build-aarch64 refusal
  with no-output-file check and the exact unknown-target message.
- Mutation check: removing `aarch64-linux, ` from the guard's expected list
  in the snapshot made `driver/default_target/default_target.test` FAIL
  (TOTAL 1 FAIL 1); restored afterwards. The guard bites locally on Linux.

## Gate results (Linux, python3, -j2, --no-cache, snapshot)

- Targeted `driver/default_target cfg_target ui/cfg ui/linux_target`:
  TOTAL 28 PASS 27 FAIL 0 SKIP 1 (linux_target.test windows-only skip —
  not a PASS).
- Smoke `--smoke`: TOTAL 61 PASS 56 FAIL 0 SKIP 5.
- archcheck: 516 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T682z`: OK.
- `ci_hosted.py --check` with empty cache dir: OK. (With the shared local
  cache it reports `run/target_desc/target_desc.test` recorded 128 s > 120 s
  from local durations.json — a local artifact, absent on a fresh CI
  checkout; not T682z.)

## Not verified / pre-accept notes

- Real Windows leg: not run here. linux_target.py cannot run end-to-end on
  a Linux host (it expects `run --target x86_64-linux` to be refused); the
  changed segment's commands/messages were verified directly above, the
  rest of the script is untouched. Whether the Windows job has a further
  failure behind this one is only visible from the next CI run.
- `taskctl changes T682z` currently REFUSED for bookkeeping reasons, not
  code: (1) impl report has no parsable `## Files changed` section — add
  the 2 test files before accept; (2) 10 dirty T599f/T655 files sit under
  T682z paths — accept T599f/T655 first (or otherwise clear them) so they
  are not swept into / blocking the T682z accept.

VERDICT: PASS round=0
