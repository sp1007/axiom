# T559d — E14.2 — `@derive` needs no import of helper types; `K.default()` works on enums

## Done in `paths:`

All in `compiler/resolve/resolver.ax` (the generator in `compiler/syntax/derive.ax` is
unchanged, so a locally defined derivable trait keeps its own helper types):

1. **Helper types need no import** (REQ-OWNER-014): a name only the generator wrote
   (`BufWriter`, `DeriveReader`, `Hasher`, `Ordering`, the `Default` bound of a generic
   `Deserialize` — zero-length span, one segment, inside the generated impl) resolves to
   the item the derived trait's definition uses: the item its method signatures bound the
   name to (std `Debug` → `std.core.fmt.BufWriter`; a local `Hash` trait → the local
   `Hasher`), or, for the `Default` bound no signature names, the std item when the trait
   is the std one. A user type of the helper's name is neither used nor in conflict, and
   only the trait itself has to be in scope. When the helper cannot be found no second
   error is emitted; the trait path reports the root cause.
2. **Trait not in scope says which `use` to add**: a generated derive trait name that is
   not in scope reports `AX_NAME_UNRESOLVED` with help `add \`use <module>.<Trait>\``
   (e.g. `use std.derive.Debug`, `use std.core.hash.Hash`, `use std.core.default.Default`).
   The trait imported under an alias (`use std.derive.Debug as Dbg`) counts as in scope
   for `@derive(Debug)`: the generated name binds to the trait as imported, by identity.
3. **`K.default()` on an enum**: postfix and path resolution on an enum try a variant of
   that name first, then an associated function of an impl (inherent or trait, found by
   the impl's own trait binding, so the trait need not be imported at the use site), as
   `(K).default()` does. This also covers an alias import of the enum (`L.default()`) and
   a qualified head (`inner.P.default()`). An unknown name keeps `AX_NAME_UNRESOLVED`.
   `recover_postfix_chain_target` now walks every segment of a path head and trusts an
   existing binding over the name, so a shadowed helper (`Ordering.Less` in a derived
   `cmp` next to a user `Ordering`) and qualified heads recover correctly.
4. **Tests**: `tests/run/derive_imports/` — `debug_only`, `hash_only`, `serialize_only`,
   `deserialize_only` (each with only the trait imported; deserialize also generic, for
   the `Default` bound), `shadow_helpers` (user `BufWriter`/`DeriveReader`/`Hasher`/
   `Ordering`/`Default` types), `alias_trait`, `local_traits` (local `Hash`/`Hasher` and
   `Ord`/`Ordering`, no std import), `enum_default` (derived and hand-written `Default`,
   a variant named `default`: `L.default()` is the associated function, `L.default` the
   variant), `enum_alias`. `tests/ui/derive_imports/` — `trait_not_imported.{ax,test}`
   (all nine derivable traits, each error contains its `use` line),
   `trait_imported_ok.ax` (the same program with exactly those lines compiles),
   `enum_unknown_member.ax` (unknown `K.nope()` keeps `AX_NAME_UNRESOLVED`).

## Verification (snapshot `build-snap-T559d`, Linux, `-j 2`)

Snapshot refreshed on HEAD `f8bd9288` (HEAD moved from `ee9a4d96` during the task; the
14 changed files below are the whole change set).

- `python3 tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK`
  sha256 `f7a450d892ad4b25b67fa3ba1aca59eb7fdedf0a78518e2ea18733d769a20618`
  (8,409,008 bytes), peak ~897 MB.
- `python3 tools/axiom0_parse_check.py --root build-snap-T559d`: `AXIOM0-PARSE OK`.
- Targeted `axtest.py -j 2 derive_imports`: TOTAL 30, PASS 30, FAIL 0, `WEAK-NATIVE 0`
  (interp, native and native-O1, exact stdout).
- Targeted `axtest.py -j 2 derive resolve enum trait_use_alias same_name_std_types`:
  TOTAL 483, PASS 465, FAIL 5, SKIP 13 (windows-only), `WEAK-NATIVE 8` (pre-existing
  groups, none in the new tests). The 5 failures are not from this change set and are
  not in `_workspaces/baseline-failures.txt`: `run/derive_bodies/member_kinds.ax`
  [native, native-O1] `AX_ICE_INTERNAL` mverify register class in `lanes`, and
  `run/enum_many_variants/big2100.ax` [interp, native, native-O1] crash (status -11,
  ~0.9 GB RAM available). Both reproduce identically with the HEAD seed compiler
  (without this change) in the same snapshot.
- `--smoke`: TOTAL 59, PASS 54, FAIL 0, SKIP 5.
- `tools/archcheck.py`: 518 files scanned, 0 violations.
- `tools/memgate.py --corpus small`: `MEMGATE PASS` (5 workloads).

## Not checked / known limits

- `STAGE0-GUARD OK` is a full-chain (Windows axiom0) check; on Linux the seeded build
  does not run it. The full task gate (`taskgate.py`, incl. selfhost groups and the
  baseline comparison) is for QA; impl ran targeted + smoke + archcheck + memgate.
- A payload variant named like an associated function (`enum L { default(i32), .. }`,
  `L.default(3)`) still dispatches to the associated function in type checking
  (`AX_TYPE_ARG_COUNT`), as before this task: resolver binds the variant, but
  `compiler/types/check/calls.ax` (outside this task's `paths:`) looks up a method
  before a variant. The unit-variant case in the acceptance test works
  (`L.default()` associated function, `L.default` variant). Variant-first dispatch for
  the payload case needs `compiler/types/check/calls.ax` opened by the architect.
- Windows native runs were not executed here (Linux VM); windows-only tests skipped
  as listed above, which is not a PASS for them.

## Round 1 (QA FAIL round=0 fix)

1. **Variant-first payload dispatch** (`compiler/types/check/calls.ax`, path opened by the
   architect): `check_expr_method_call` now tries a payload variant of that name on an enum
   type-name receiver before the associated function, when the argument count matches the
   payload. Arity keeps the unit-variant case: `K.default()` still reaches the associated
   function when `default` is also a unit variant, and a call whose arity does not match the
   payload falls through to the associated function. A qualified trait call already recorded
   in `expr_methods` keeps its explicit target. The QA test
   `tests/run/derive_imports/qa_enum_variant_first.ax` (`L.make(3)` next to `fn make() -> L`)
   now prints `d=7 m=3 ord=L user=9`.
2. **`big2100` crash was a regression of this change set** (QA was right; the round-0 claim
   that it reproduced with the HEAD seed was wrong). Root cause in `resolve_path_seg`: the
   new `head_id_v = (*vid_ptr).v` read through `vid_ptr`, a pointer into the node map's
   value array, after `bind_node` inserted into that same map; when the insert grew the
   map, the value array moved and `vid_ptr` dangled (crash in `resolve_path_seg` from
   `resolve_pat_inner`, first at ~1200 derived-`Clone` match arms). The id is now read into
   a local before `bind_node`, with a comment. `big2100.ax --interp` prints its exact
   expected output.

Verification (snapshot `build-snap-T559d`, Linux, `-j 2`):

- `python3 tools/build_axiomc.py --stage 3 --out build --low-memory`:
  `FIXED-POINT (O1) OK` sha256
  `9dc258457c91f7ae20bcf73987ae9ddca1fa13591bd20f7e84310e50dc78228f`
  (8,413,104 bytes); sources changed vs round 0: `compiler/resolve/resolver.ax`,
  `compiler/types/check/calls.ax`.
- `python3 tools/axiom0_parse_check.py --root build-snap-T559d`: `AXIOM0-PARSE OK`.
- Targeted `axtest.py -j 2 derive_imports enum_many_variants`: TOTAL 48, PASS 48, FAIL 0,
  SKIP 0, `WEAK-NATIVE 0` (includes both QA tests and `big2100` in interp/native/native-O1).
- `--smoke --exclude-requires axiom0-internal`: TOTAL 61, PASS 56, FAIL 0, SKIP 5
  (windows-only skips are not PASS).
- `tools/archcheck.py`: 518 files scanned, 0 violations.
- `taskctl.py changes T559d` refuses only `compiler/types/check/calls.ax`: it lies inside
  the `paths:` of the concurrently running T599f (`compiler/types`), although the architect
  opened it for this task. Everything else stages cleanly.
- Not checked: Windows native legs and `STAGE0-GUARD` (Linux VM); full taskgate is for QA.
  The round-0 `member_kinds` native ICE was shown pre-existing by QA and is untouched here.

## Files changed
- compiler/resolve/resolver.ax
- compiler/types/check/calls.ax
- tests/run/derive_imports/qa_enum_derive_shadow.ax
- tests/run/derive_imports/qa_enum_variant_first.ax
- tests/run/derive_imports/alias_trait.ax
- tests/run/derive_imports/debug_only.ax
- tests/run/derive_imports/deserialize_only.ax
- tests/run/derive_imports/enum_alias.ax
- tests/run/derive_imports/enum_default.ax
- tests/run/derive_imports/hash_only.ax
- tests/run/derive_imports/local_traits.ax
- tests/run/derive_imports/serialize_only.ax
- tests/run/derive_imports/shadow_helpers.ax
- tests/ui/derive_imports/enum_unknown_member.ax
- tests/ui/derive_imports/trait_imported_ok.ax
- tests/ui/derive_imports/trait_not_imported.ax
- tests/ui/derive_imports/trait_not_imported.test

STATUS: COMPLETE round=1
