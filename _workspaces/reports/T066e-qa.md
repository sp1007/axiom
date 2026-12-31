# T066e QA

## Round 0

Gate in snapshot `build-snap-T066e` (branch `muse`, HEAD 35a1cd77, Linux, python3 -j2):

- taskgate exit 0: axtest TOTAL 323 PASS 273 FAIL 0 SKIP 50, baseline OK, WEAK-NATIVE 0, archcheck 512 files 0 violations, memgate PASS.
- Targeted `linux_c_abi c_constructors`: TOTAL 13 PASS 13 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only skips, not passes).
- Fixed point: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 7730ee084b1dae48...
- `tools/axiom0_parse_check.py --root build-snap-T066e`: AXIOM0-PARSE OK.
- `taskctl changes T066e`: exit 0. Harness: 1 pre-existing environment problem (`core.hooksPath=/dev/null`).
- Adversarial: common symbol with 4096 alignment merged across two objects (5000-byte and 10-byte definitions) is 4096-aligned and zeroed at the tail (prints 42); a real clang `--target=x86_64-windows-msvc` `.CRT$XCU` constructor object is refused with `AX_LINK_BAD_OBJECT` naming file and section.
- Mutation: changing the `output_names` expectation `get.o` to `get.obj` in the snapshot makes the test FAIL (1/1); restoring byte-identical makes it PASS again.

### Finding (blocking): explicit `-o` silently renamed

AXS-ELFS-035 scopes the Linux names to "when `-o <path>` is omitted". The implementation cannot distinguish an explicit `-o` equal to the old Windows-style default from the default itself (disclosed in the report; `compiler/driver/opts.ax` is outside the task paths), and renames it silently. Reproduced with the snapshot compiler:

- `build --target x86_64-linux --kind obj -o get.obj get.ax` writes `get.o`, no `get.obj`.
- `build --target x86_64-linux --kind lib -o get.lib get.ax` writes `libget.a`, no `get.lib`.

A build script asking for an exact output path gets a different file with exit 0. Fix needs an explicit-`-o` flag threaded from `compiler/driver/opts.ax` (architect: extend paths), plus regression cases for `-o <stem>.obj` / `-o <stem>.lib` in `output_names.py`. Everything else in the task passes the gate above.

Unchecked on Linux: Windows execution and the real Windows bootstrap leg (only axiom0 parse check); 50 taskgate skips and 5 smoke skips are windows-only, not passes.

VERDICT: FAIL round=0

## Round 1

Gate in snapshot `build-snap-T066e` (branch `muse`, Linux, python3, -j2):

- Fixed point: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == fbf5c07ff0d2bf72...`, matches the report.
- taskgate exit 0: axtest TOTAL 322 PASS 272 FAIL 0 SKIP 50, baseline OK, archcheck 512 files
  0 violations, memgate PASS, WEAK-NATIVE 0, smoke-check OK.
- `tools/axiom0_parse_check.py --root build-snap-T066e`: AXIOM0-PARSE OK.
- `taskctl changes T066e` exit 0. Harness: 1 pre-existing environment problem
  (`core.hooksPath=/dev/null` forced by the VM), unrelated to this task.
- Explicit `-o`, checked by hand with the snapshot compiler on Linux: `-o get.obj` (kind obj)
  writes exactly `get.obj`, `-o get.lib` (kind lib) writes exactly `get.lib`, `-o=get.obj`
  also exact; defaults unchanged (`get.o`, `libget.a`). `--output=` is not an option
  (rc 2, unknown option — pre-existing, not part of this task). The round-0 blocking finding
  is fixed.
- Mutation: expected file of the `linux_explicit_stem_obj` case changed to `get.o` in the
  snapshot copy → test FAILs (rc 1, `files=['get.obj'] want=['get.o']`); restored
  byte-identical (`cmp` clean) → PASS again.

Unchecked on Linux: 50 taskgate skips (windows-only legs), Windows execution of the linked
exe, real Windows CI bootstrap — `axiom0_parse_check` only. Skips are not passes.

VERDICT: PASS round=1
