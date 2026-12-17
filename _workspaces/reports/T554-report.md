# T554 — E14.1: Native materialization of lifted comptime aggregates, static tables & .rdata/.data/.bss emission

## Summary

Investigation first: almost everything the task asks for already exists on `main` (T537 `static` / `static mut` emission,
T552 comptime lifting, ADR-0004 `.rdata` constant tables, T525-era COFF/PE `.rdata` / `.data` / `.bss` writers). No source
file inside this task's paths (`compiler/lir`, `compiler/target/x64`, `compiler/obj`) needed a change: every probe of
comptime-generated tables, nested structs / enums / tuples / `Str`, alignment, `.bss` and address identity already produced
the interpreter's result natively at `-O0` and `-O1`. The deliverable of this round is therefore the missing differential
and image-level test coverage, plus one real native defect found by the probes that cannot be fixed inside the task's
paths (moved to T583, see the gap section).

### What already works (verified with the T536 snapshot compiler, `build-snap-T536/build/axiomc2.exe`)
- A `comptime fn`-built table in a `const` (`.rdata` table, indexed in place) and in a `static` (immutable `.rdata`):
  CRC-32 table, 2-D `[4][4]u8`, 64 KiB `[16384]u32`, `[3]Str` with non-ASCII text, `[3](i16, bool)`, empty `[0]u8`.
- Nested structs / arrays / tuples / enums with struct, scalar and `Str` payloads, `f64` fields, `i128`/`u128` elements.
- Placement: immutable `const` / `static` -> `.rdata` (read-only), non-zero `static mut` -> `.data`, all-zero `static mut`
  (including one built by `comptime fn zero_block()`) -> `.bss` (`SizeOfRawData = 0`, no file bytes).
- Address identity: one stable address per `static`; two `static`s with equal contents are two objects; `const` copies are
  independent values (mutating a local copy never changes the `const`).
- No comptime VM in the image: no interpreter / evaluator strings, `kernel32` as the only import, no generated table inside
  `.text` as immediates, two builds are byte-identical, `objdump -h` accepts the image and agrees on the section flags.

## Gap and follow-up T583 (rescoped by the architect, unblock-T554)

A `view<[T]>` / `view<[Str]>` field inside a lifted `const` / `static` aggregate that points into a `const` table is
miscompiled natively (`len` is right, the data pointer is the interpreter's synthetic address, the first element access
segfaults); `view(STATIC_ITEM)` inside a `const` / `static` initializer is rejected with `AX_CONST_OVERFLOW` in both modes.
Root cause: the lifted aggregate is the raw interpreter memory image (`compiler/interp_opt/session.ax`) and the backend
(`compiler/backend/session.ax`, duplicated in `compiler/driver/pipeline.ax`) relocates only `Str` and `fn` slots. The fix
needs three files outside this task's `paths:`, so the architect moved it to **T583** (SPEC-60 AXS-CTM-011 / AXS-CTM-034).
T554 records the gap as an oracle-first test:

- `tests/run/comptime_native/view_field_in_const_aggregate.ax` carries `// native-after: T583` and an exact `// stdout:`.
  It passes under `--interp` and its two native modes are SKIPped ("native after T583"). T583 must make native pass and
  remove the directive (`grep -rn "native-after: T583" tests` then prints nothing). It covers `view<[u16]>` and
  `view<[Str]>` fields in a `const`, a `static` and a `static mut` (all `view(CONST_ITEM)`).

## Other observations (follow-ups, not blocking)
- User `comptime fn` bodies are still compiled into the object / `.text` as ordinary, unreferenced functions (`inspect --emit=obj`
  lists them as symbols). This is dead code, not a VM, and SPEC-60 only says unused comptime declarations *may* be removed;
  skipping their emission is a driver / backend change (`compiler/driver/pipeline.ax`); the architect did not file it. The placement oracle therefore
  forbids interpreter / evaluator names in the object but does not forbid user `comptime fn` names.
- `const` deduplication of identical tables is optional; the oracle accepts 1 or 2 copies of an identical `const` table
  and requires 2 copies for two identical `static`s.

## Tests added (all pass; `interp`, `native`, `native-O1` unless noted)

Final run in the task snapshot (`python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T554`, then `python tools/build_axiomc.py --out build`:
STAGE2/STAGE3 O1 OK, FIXED-POINT OK, STAGE0-GUARD OK; compiler `build-snap-T554/build/axiomc2.exe`):
`python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --verbose comptime_native` ->
`TOTAL 19 PASS 17 FAIL 0 SKIP 2 XFAIL 0`, `WEAK-NATIVE 0` (the 2 SKIPs are the `native-after: T583` gap test in the two
native modes). All run tests carry an exact `// stdout:` and `// exit:` (or the `.test` stdout marker), so a native pass is
evidence of the values, not of exit code 0.

- `crc_table_const_static.ax` — CRC-32 table built by `comptime fn` as `const` and `static`; checksums of a UTF-8 text
  and `"123456789"` (independent Python CRC-32 values), table sum 549755813760.
- `nested_enums_structs_views.ax` — struct of arrays of structs with `Str` / tuple fields, enum variants with struct,
  scalar and `Str` payloads, `const` and `static` copies, runtime `view<[u16]>` over a static table.
- `static_view_fields_identity.ax` — stable static address across
  functions, element-address arithmetic through a view, two equal statics at distinct addresses, `const` copy isolation,
  `static mut` persistence.
- `mixed_widths_alignment_bss.ax` (`modes: interp native`) — natural alignment of `u64` / `f64` / `u128` fields in
  `.rdata`, `bool` / `i16` / `u8` fields, a comptime-built 64 KiB zero `static mut` (`.bss`) and a comptime-built non-zero
  `static mut` (`.data`) with stores that persist.
- `grid_names_big_tables.ax` — 2-D table, `[3]Str` with non-ASCII text, 64 KiB `u32` table, tuple table, empty array.
- `view_field_in_const_aggregate.ax` (`native-after: T583`, interp only until then) — see the gap section above.
- `section_placement.test` + `section_placement_oracle.py` + `placement_probe.ax.in` — builds the probe at `-O0` / `-O1`,
  runs it, parses the PE32+ (sections, flags), checks the marker bytes of each comptime table land in the right section
  (`.rdata` read-only, `.data` writable initialised, `.bss` zero-fill with no file bytes), `Str` text in `.rdata`,
  no table inside `.text`, no VM strings / imports other than `kernel32`, determinism, `objdump -h` agreement and
  COFF symbol names (`inspect --emit=obj`).

## Verification notes
- No compiler source was changed (paths `compiler/lir`, `compiler/target/x64`, `compiler/obj` untouched); the work is
  test coverage plus the gap test. The full-suite gate is the orchestrator's (`taskctl snapshot T554` is already in
  `build-snap-T554`).
- `grep -rn "native-after: T554" tests` prints nothing; the only new directive is `native-after: T583`.
- Not touched: T577 / T557 WIP files, `compiler/interp/*`, `docs/`, generated selfhost bundles.

## Files changed
- tests/run/comptime_native/crc_table_const_static.ax
- tests/run/comptime_native/nested_enums_structs_views.ax
- tests/run/comptime_native/static_view_fields_identity.ax
- tests/run/comptime_native/mixed_widths_alignment_bss.ax
- tests/run/comptime_native/grid_names_big_tables.ax
- tests/run/comptime_native/view_field_in_const_aggregate.ax
- tests/run/comptime_native/placement_probe.ax.in
- tests/run/comptime_native/section_placement_oracle.py
- tests/run/comptime_native/section_placement.test
- _workspaces/reports/T554-report.md

STATUS: COMPLETE round=0
