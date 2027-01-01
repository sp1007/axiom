# T663a QA — round 0

Gate in snapshot `build-snap-T663a` (Linux, `-j 2`, compiler = main-tree
`build/axiomc2` of 2026-12-30 since the snapshot has no build of its own;
the encode module is not wired into the driver):

- Targeted `encode/aarch64` 2/2 PASS `--no-cache`, WEAK-NATIVE 0 —
  existing probe plus `a64_as_diff.test` (692 checked, 0 wrong against
  clang `--target=aarch64-linux-gnu -march=armv8.3-a` and the stored
  `a64_as_words.txt`; GNU as itself is not installed in this VM, the
  test prefers it when present).
- Smoke 61 total / 56 PASS / 0 FAIL / 5 skip windows-only
  (WEAK-NATIVE 1 in the smoke pick, not in the task's tests).
- archcheck 534 files, 0 violations. `axiom0_parse_check` OK.
- Harness 9 problems, all pre-existing/other tasks (T559y/z acceptance,
  T564y/z front-matter, hooksPath). `taskctl changes T663a` refused
  only because `encode/mod.ax` also lies in running T664a's paths —
  accept must keep the two tasks' hunks apart (T664a WIP appended at
  the end of the same file).
- Taskgate exit 1: TOTAL 236 PASS 196 FAIL 4 SKIP 36; memgate PASS
  5 workloads. The 4 fails are all `linux_c_abi`
  (`sysv_runtime`, `weak_common`, `linux_c_abi`, `output_names`) —
  the known stale-compiler artifact: the 2026-12-30 compiler predates
  T659's Linux output naming (`get.obj` vs expected `get.o`), and the
  AArch64 encode module is not imported by the driver, so it cannot
  cause them. Recorded, not hidden.

Adversarial, independent of the stored table: assembled 15 forms with
clang aarch64 (fsub/fmul `.4s`/`.2d`, ccmn/ccmp imm, fnmadd/fnmsub,
fcmp-to-zero, fcmp with s31, ldapr/ldaprb/ldaprh, 32-bit logical
immediate, 64-bit bitmask) and hand-checked the words against the
fixed bases — all match (e.g. `fsub v0.4s` = `4ea2d420`,
`ccmn x0,x1,#5,eq` = `ba410005` with bit 30 clear,
`ldapr x10,[x11]` = `f8bfc16a`, `fcmp d8,#0.0` = `1e602008`).

Mutation: flipped the first hex digit of `a64_as_words.txt` in the
snapshot — `a64_as_diff` FAILed as required; restored byte-identical
(`cmp` clean) and targeted is green again 2/2.

Not verified: Windows leg, GNU as itself, `axiom0 build` on the bundle
(encode module not in the Windows bundle, no new pointer bindings),
QEMU/hardware. Acceptance item "add the same comparison to T679" is
outside this task's paths — architect to add that line to T679.

VERDICT: PASS round=0
