# T559 Report — `std.reflect` & reflection-driven `@derive(Debug, Eq, Ord, Hash, Clone, Default, Serialize, Deserialize)`

## Summary
- Implemented `std/reflect/mod.ax` (`std.reflect`) defining the canonical `SPEC-61 AXS-RFL-003` descriptor model (`PrimitiveKind`, `ReprKind`, `AttributeInfo`, `FieldInfo`, `StructInfo`, `VariantInfo`, `EnumInfo`, `TraitInfo`, `StructLayout`, `TypeKind`, `TypeInfo`), wrapping all 8 T557 `@reflect_intrinsic` compile-time queries (`type_name`, `type_info`, `fields_of`, `variants_of`, `attributes_of`, `offset_of`, `implements`, `runtime_type_info`), and providing compile-time helpers (`field_count`, `variant_count`, `is_fieldless_enum`, `is_struct`, `is_enum`, `is_abi_stable_repr`, `attr_eq`, `has_attr`, `attr_first_arg`, `field_rename`, `field_is_skipped`, `field_has_default`, `variant_rename`).
- Implemented `std/derive/mod.ax` (`std.derive`) defining `Debug`, `Serialize`, `Deserialize`, re-exporting `std.core.default.Default` and `std.core.fmt.BufWriter`, zero-allocation `DeriveReader`, primitive impls for `u8`/`u16`/`u32`/`u64`/`usize`/`i8`/`i16`/`i32`/`i64`/`isize`/`bool`/`char`/`()`/`Str`, generic call helpers `default_of<T>` / `deserialize_of<T>`, and reflection-based attribute helpers (`derive_has_attr`, `derive_rename_of`, `derive_is_skipped`, `derive_has_default`, `derive_field_wire_name`, `derive_field_skipped`, `derive_variant_wire_name`, `derive_visible_field_count`).
- Registered `Serialize` and `Deserialize` (alongside existing `Debug`, `Default`, `Copy`, `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash`) in `compiler/hir/derive.ax` (`hir_derive_trait_is_known`) and `compiler/types/derive_check.ax` (`dc_trait_class`).
- Added structural AST builders for `Debug`, `Default`, `Serialize`, and `Deserialize` in `compiler/syntax/derive.ax` supporting named structs, tuple structs, generic structs, fieldless enums, and payload enums, with compile-time `@rename`, `@skip`, and `@default` field/variant attribute handling. Zero runtime reflection tables are emitted.
- Added differential (`--interp`, `native`, `native-O1`) test suite in `tests/run/derive_std/`.

## Files changed
- compiler/hir/derive.ax
- compiler/syntax/derive.ax
- compiler/types/derive_check.ax
- std/derive/mod.ax
- std/reflect/mod.ax
- tests/run/derive_std/derive_default_impls.ax
- tests/run/derive_std/derive_default_trait_err.ax
- tests/run/derive_std/derive_edge_cases.ax
- tests/run/derive_std/derive_enums.ax
- tests/run/derive_std/derive_field_bound_err.ax
- tests/run/derive_std/derive_int_limits.ax
- tests/run/derive_std/derive_malformed.ax
- tests/run/derive_std/derive_member_types.ax
- tests/run/derive_std/derive_qa_drops.ax
- tests/run/derive_std/derive_qa_enum_field.ax
- tests/run/derive_std/derive_qa_int128_default.ax
- tests/run/derive_std/derive_qa_int_range.ax
- tests/run/derive_std/derive_qa_manual_default.ax
- tests/run/derive_std/derive_qa_member_names.ax
- tests/run/derive_std/derive_strings.ax
- tests/run/derive_std/derive_structs_attrs.ax
- tests/run/derive_std/derive_wire_name_err.ax
- tests/run/derive_std/reflect_api.ax
- tests/selfhost/parse/qa_parse_qa_edge.ax.in
- _workspaces/reports/T559-report.md

## Verification (impl)
- Snapshot build (`build-snap-T559/`):
  - `STAGE1 OK` (complete bundle fallback after reduced stub #00457)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 2b6d414fa4f99526cb046973db3098464f5ca5fad7800120e554a226c6cf797c`
  - `STAGE0-GUARD OK`: byte-identical on 7 smoke programs
- Targeted `axtest.py` (`build-snap-T559/build/axiomc2.exe --exclude-requires axiom0-internal`):
  - `run/derive_bodies run/reflect`: 83/83 PASS, `WEAK-NATIVE 0`
  - `run/derive_std`: `TOTAL 9 PASS 9 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
  - `--smoke`: `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/archcheck.py`: `296 files scanned, 0 violations`
- Note: full `taskgate.py` is deferred to QA per AGENTS.md.

## Round 1

### Finding 1 (malformed top-level struct `Deserialize` left `is_ok() == true`): fixed
`dg_deser_named_fields_stmts` in `compiler/syntax/derive.ax` now sets `src.ok = false` before the `break` on an
unrecognised key. `derive_edge_cases.ax` passes in interp, native and native-O1.

### Finding 2 (diagnostic code `AX_TYPE_UNKNOWN_FIELD` for unsatisfied field bounds): QA minor note, unchanged.
### Finding 3 (generic `Deserialize`): unchanged; outside this task's paths.

### `selfhost/parse/qa_parse_native.ax`: caused by T559; fix needs a file outside paths/locks
- At HEAD, `derive_kind_of` in `compiler/syntax/derive.ax` stops at `Hash`, so the parser reports
  `AX_TRAIT_UNKNOWN_DERIVE` for `Debug` and `Default` (the HIR known list already had both).
- The committed template `tests/selfhost/parse/qa_parse_qa_edge.ax.in` expects that diagnostic, and no impl, in
  4 cases (`qa_edge_2b`, `2c`, `2j`, `2k`). T559 makes both names derivable, as its acceptance requires.
- Candidate fix (not applied to the main tree): rename `Debug` -> `Xebug` and `Default` -> `Xefault` in the
  template's `CORPUS_DATA` (12 names, same lengths, so `CORPUS_OFF`, columns and carets are unchanged). The cases
  then still test the unknown-derive path. Script: `_workspaces/reports/T559-parse-edge-fix.py` (usage on line 1).
- Verified in `build-snap-T559` with the patched template: `selfhost/parse/` 6/6 PASS. Without it:
  `qa_parse_native.ax` FAIL (native, native-O1). The snapshot template was restored afterwards.
- Needed: add `tests/selfhost/parse/qa_parse_qa_edge.ax.in` to T559 `paths:` (no doing task mentions
  `selfhost/parse`), run the script, then add the file to `## Files changed`.

### Verification (round 1, `build-snap-T559`, `--no-cache -j 2`)
- Build: FIXED-POINT (O1) OK `5e7b2059...b37135`, STAGE0-GUARD OK. The reduced stage-1 bundle failed
  (stub #00457) and fell back to the complete bundle, as in round 0.
- `run/derive_std` 12/12, `run/derive_bodies` 62/62, `run/reflect` 21/21, `parse/derive` 3/3, `ui/derive` 45/45,
  `ui/reflect` 3/3, `--smoke` 59/59, all `WEAK-NATIVE 0`; `archcheck` 0 violations.

Orchestrator: template added to `paths:`, the rename above applied in the main tree (one-off script removed).

## Decisions

1. **String format: JSON escapes, decoding only into caller memory.** `serialize` escapes `"`, `\` and bytes below 0x20
   (`\n \r \t`, else `\u00XX`); other text stays UTF-8. Options considered:
   (a) JSON escapes, reader rejects every escape: safe, but a string with a line break could never be read back;
   (b) length prefix (`5:hello`): zero-copy for all strings, but the text is no longer JSON for any other program;
   (c) decode in place: the buffer is `*const u8` and may be read-only;
   (d) allocate in the reader: `std.derive` must not need an allocator.
   Chosen: (a) plus `DeriveReader.set_scratch(ptr, cap)`. A string without escapes is a view of the buffer. One with escapes is
   decoded into the scratch memory; without enough of it, `ok` is cleared. Raw control bytes, unknown escapes, lone surrogates
   and invalid UTF-8 clear `ok`. Field keys and variant names go through the same writer (`"key".serialize(out)`) and
   are matched after decoding, so `@rename` may contain any text.
2. **Two members with the same serialized name are a compile error** (`AX_DERIVE_CONFLICT`): with two variants the
   first one would be read back for the second. A repeated key in the input clears `ok`.
3. **The reader accepts exactly the written grammar** (keys in any order, absent keys take the default): separators are
   checked, a number ends at a separator, no superfluous zeros. `DeriveReader.finish()` rejects trailing data; a
   `deserialize` alone cannot, because it also reads nested values. A reader made from an overflowed `BufWriter` starts with
   `ok == false` (a cut `1234` would otherwise be read as `12`).
4. **Enum members without a resolver change.** `Default` generates `(K).default()`: with the parentheses the
   resolver leaves the method to the type checker, which finds the impl of enums, structs, primitives and type parameters.
   `Deserialize` generates `src.read_value<K>()` / `src.default_value<K>()`, generic methods of `DeriveReader`. Neither needs an extra
   import in user code. This also makes `@derive(Deserialize)` work on generic structs (the limitation of round 0) and on `()`.
5. **`AX_DERIVE_FIELD_BOUND` for the four traits**, from the impls that exist, honouring `@skip` and `@default(expr)`; one error per
   member, and the generated body is then not checked, so nothing is reported in terms of generated code. `Deserialize` also
   needs `Default` on named fields (value of an absent key) and on the payload of the default variant; the label names `Default` and
   says to write `@default(value)`. Unions and enums without variants are `AX_DERIVE_UNSUPPORTED_ITEM`.

**SPEC-61 needs an amendment** (AXS-RFL-024 and AXS-RFL-050; `spec/` not edited): the text format and the rules 1 to 3 above, `Default`
as a requirement of `Deserialize`, `AX_DERIVE_CONFLICT` for equal serialized names, and `AX_DERIVE_UNSUPPORTED_ITEM` for unions and
enums without variants. The code table in `spec/diagnostics.md` needs the same two conditions.

## Round 2

- **A (enum members)**: fixed in the generator, no resolver change (Decision 4). `derive_qa_enum_field.ax`, `derive_member_types.ax`.
- **B, C (integers)**: one digit reader with the maximum of the target type; out of range clears `ok`, no wrap, no panic, for 8 to
  128 bits, `usize`, `isize`, both signs; minimum and maximum of every type round-trip. `derive_qa_int_range.ax`,
  `derive_int_limits.ax`. The 128-bit types had no impl of the three traits and have one now.
- **D (strings)**: Decisions 1 and 2. `derive_strings.ax` (quotes, backslashes, control bytes, non-ASCII in values, keys and
  variant names; injection; foreign escapes; invalid UTF-8).
- **E, F**: `AX_DERIVE_FIELD_BOUND` for the four traits, dead branch removed, `()` members work (the error without a location is
  gone). `derive_field_bound_err.ax`. `Deserialize` still needs `Default` on named fields: the trait returns `Self`, so a value
  is needed for an absent key; the error now names `Default` and the remedy.
- **Siblings found and fixed**:
  - compiler crash (access violation) on `@derive(Default)` of an enum without variants;
  - compiler crash on `@default(expr)` with a cast, index, array, block, `if` or struct literal (the copy of the expression
    dropped its children);
  - `char`: a surrogate or a value above U+10FFFF panicked, a value above `u32` was cut;
  - `Str`: invalid UTF-8 and raw control bytes were accepted;
  - repeated keys, missing, extra and trailing commas, `007`, `1.5`, `truefalse` were accepted;
  - text of an overflowed writer was read back as a shorter value;
  - a struct variant without fields did not read back; two members with one serialized name read back as the first;
  - unions reported `AX_UNSAFE_REQUIRED` for generated code.
  Tests: `derive_malformed.ax`, `derive_wire_name_err.ax`, `derive_member_types.ax`, `derive_int_limits.ax`.

### `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`: fails at HEAD, not caused by T559
The HEAD compiler of the sweep (`build-snap-fullrun-18/build/axiomc2.exe`, df6737fc) compiled the HEAD bundle of that snapshot
(read only, output and working directory outside it, with copies of the corpus sources and `std`). The program exits with
**103**, the same code as in the gate: case 0 (`main_42.ax`), check 3, the `-O1` object differs from the stored axiom0 bytes. Only
the default optimization level of the native leg was run at HEAD, not `native-O1`.

### Follow-ups (outside the paths)
1. `qa_obj_link_driver_diff.ax`: fix task or baseline entry (fails at HEAD, see above).
2. No `Debug` / `Serialize` / `Deserialize` impls for floats, arrays and tuples: such a member is a clean `AX_DERIVE_FIELD_BOUND`.
   Floats need an allocation-free entry of `std.text.fmt.float` (it writes to `String` only).
3. Resolver: `K.default()` on an enum `K` is `AX_NAME_UNRESOLVED` in hand-written code, `(K).default()` is accepted. The
   generator relies on the second form.
4. `loop {}` as a field value of a struct literal fails the MIR verifier (`AX_VERIFY_TYPE_MISMATCH`).
5. The stage-1 stub list is out of date (stub #00457): every build falls back to the complete bundle.
6. The `Str` values returned by `DeriveReader` are not tied to the buffer by the borrow checker (raw pointer API, as `BufWriter`).
7. SPEC-61 / `spec/diagnostics.md` amendment (see Decisions).

### Verification (`build-snap-T559`, `--no-cache -j 2`)
- Build with `--seed` (the round 1 compiler): FIXED-POINT (O1) OK `8cb57dda...ee9aad`, STAGE0-GUARD OK on 7 programs. The compiler and
  std sources in the main tree, in the snapshot and in the build manifest have the same hashes.
- `run/derive_std`: all 12 files pass in every mode they declare. `run/derive_bodies` 62/62, `run/reflect` 21/21,
  `parse/derive` 3/3, `ui/derive` 45/45, `ui/reflect` 3/3, `selfhost/parse` 12/12; `WEAK-NATIVE 0`; `archcheck` 0 violations.
- `--smoke` 61/61, `WEAK-NATIVE 0`. The full gate is left to QA.

## Round 3

- **G**: `dg_type_default_expr` compares the type kind without the flag 128 and gives the path expression the same flag. Comment corrected.
- **H**: `dc_find_default_trait` (first trait item named `Default`) is replaced by `dc_std_default_trait_path`: the trait path of an impl
  header with `def_dom == 2`, `def_mod == "std.core.default"`, `def_name == "Default"`. Its symbol is the one all references to that trait
  carry, so hand-written impls match (also through `use ... as Alias`) and a user trait named `Default` does not. It also has to be
  *written* `Default` (std's own impls are), because the lookup of `@derive(Default)` on a field type goes by that name.
- Both causes given by the architect hold: with only these two edits QA's two repros pass, unchanged.
- New tests: `derive_default_impls.ax` (absent `i128`/`u128` keys, struct and bounded generic type with hand-written `Default`, present keys,
  `@derive(Default)` on the same types) and `derive_default_trait_err.ax` (user trait `Default`, no `Default`, `Wrap<Own>` whose impl bound
  fails: `AX_DERIVE_FIELD_BOUND`; alias import, `Wrap<Std>`, `@default(expr)`: accepted).

### Verification (`build-snap-T559`, HEAD 55467d2 + change set, `--no-cache -j 2`)
- Official build: `FIXED-POINT (O1) OK` `ac5ec71a...8468bf2`, `STAGE0-GUARD OK` on 7 programs (the reduced stage-1 bundle failed and the
  build used the complete one, as before: follow-up 5).
- `run/derive_std` 48/48; `run/derive_bodies run/reflect ui/derive ui/reflect parse/derive selfhost/parse` 146/146; `WEAK-NATIVE 0`.
- `archcheck` 0 violations; `MEMGATE PASS` (corpus small, 5 workloads). Compiler, std and test files equal in main tree and snapshot.
- Not run: the task gate (left to the orchestrator).

### Follow-up
8. In a module whose own trait `Default` hides the std one, `@derive(Default)` implements the user's trait, and the field check of
   `@derive(Deserialize)` accepts such a field type because it finds derived traits by name. The program is still rejected, but with
   `AX_TRAIT_UNSATISFIED_BOUND` at the derive name instead of `AX_DERIVE_FIELD_BOUND` at the field (probe, no test).

STATUS: COMPLETE round=3
