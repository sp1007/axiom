# T664b QA round 0

Gate in snapshot `build-snap-T664b` (Linux, `-j 2`, main-tree compiler
`build/axiomc2` because the snapshot has no build of its own; the encode
module is not driver-wired, probes assemble the snapshot module source):

- Targeted `encode/aarch64 lir/aarch64_simd run/aarch64_asm`: 4/4 PASS
  `--no-cache`, WEAK-NATIVE 0.
- `a64_as_diff.py` run directly: 875 checked, 0 wrong, `A64-AS-DIFF-OK`
  (clang aarch64 reference; GNU as not in VM, stored words must match
  the assembler when present).
- Self-reporting coverage verified independently: a scratch root with an
  added `pub fn a64_enc_fake_new` makes the diff exit 1 naming it
  ("encoder functions with no assembler comparison: a64_enc_fake_new").
- Independent adversarial assembly with clang
  `--target=aarch64-linux-gnu -march=armv8.5-a+pauth+bti`: `zip1
  v1.16b,v2.16b,v3.16b` = `4e033841` (even source register, the T664a
  bug), `trn1 v1.2d` = `4ec32841`, `add v1.2d` = `4ee38441`,
  `paciasp` = `d503233f`, `autiasp` = `d50323bf` — all match the probe
  expectations / stored words.
- Smoke: 58 total, 53 PASS / 0 FAIL / 5 skip windows-only.
- Archcheck: 534 files, 0 violations. `axiom0_parse_check`: OK.
- `taskctl changes T664b`: exit 0, exactly the 7 files + report.
- Harness: 12 problems, all pre-existing/other tasks (T559y/z,
  T564y/z, T663z front-matter, hooksPath), none from T664b.
- Taskgate exit 1: TOTAL 240 PASS 200 FAIL 4 SKIP 36; memgate PASS
  (5 workloads, milestone M2). The 4 fails are all `linux_c_abi`
  (`sysv_runtime`, `weak_common`, `linux_c_abi`, `output_names`) — the
  known stale-compiler artifact: the Dec-30 main-tree compiler predates
  T659 (`--kind dll` refused, `.obj`/`.lib` output names), and the
  T664b encode module is not driver-wired, so it cannot be the cause.
  Recorded, not hidden.
- Mutation: flipping the permute base `0x4E000800` -> `0x4E000820` in
  the snapshot makes targeted FAIL 2/3; restored byte-identical
  (sha256 unchanged), targeted green again 4/4.

Not checked: Windows leg, GNU as itself, QEMU/hardware,
`axiom0 build` on the bundle, SPEC-83 sentence (outside task paths,
architect edit still needed per report).

VERDICT: PASS round=0
