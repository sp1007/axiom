# T799o report — address of the whole value, not of its first field

## Classification of the 112 grep lines at HEAD 8680bab8

The task counted 107 lines on 2026-12-25; at this HEAD the grep gives 112 lines in 22 files.

- **Stands for the whole struct, replaced (91 lines, 15 files, all inside `paths:`):**
  `compiler/backend/session.ax` 18, `compiler/types/check/unsafe_check.ax` 16,
  `compiler/types/check/profiles.ax` 12, `compiler/interp_opt/session.ax` 12,
  `compiler/own_mir_verify/session.ax` 7, `compiler/mir/builder.ax` 6,
  `compiler/types/typeck.ax` 5, `compiler/types/check/thir_emit.ax` 3,
  `compiler/mir/drop.ax` 3, `compiler/target/x64/isel.ax` 3, `compiler/interp/interp.ax` 2,
  `compiler/typeck_traits/session.ax` 1, `compiler/lir/lir.ax` 1, `compiler/lir/builder.ax` 1,
  `compiler/hir/lower.ax` 1. Forms: `address_of(*x)` / `address_of_mut(*x)` for a
  `view`/`mut_view` parameter, `address_of(x)` / `address_of_mut(x)` for a place
  (`local_cache`, `eval_arena`, `param_ty`), and `address_of(thir.interner.arena)` /
  `address_of(ctx.arena)` / `address_of(interner.arena)` where the wanted struct is that member.
  This also covers the two `address_of(thir.interner) as *const Thir` lines in profiles.ax.
- **Wanted member itself, kept and allow-listed with reasons (14 lines):**
  `address_of(thir.interner.arena) as *mut Arena` (backend/session, interp, mir/drop ×3),
  `address_of(ctx.arena) as *mut Arena` (interp), `address_of(interner.arena) as *mut Arena`
  (isel ×2), `address_of(ctx.hir) as *const HirFile` and
  `address_of(ctx.sess.interner) as *const StrInterner` (objemit), `address_of(self.data) as
  *mut T` (std/sync/mutex ×2, rwlock ×2 — the payload member itself, `T` generic).
- **Stands for the whole struct but outside `paths:` (15 lines, 5 files) — the blocker:**
  `compiler/driver/stages/build.ax` 4 (`ctx.hir.items` as HirFile ×2,
  `ctx.sess.interner.bytes.head` as StrInterner ×2),
  `compiler/driver/stages/frontend.ax` 3 (`ctm_cache.entries` as CtmCache,
  `ctm_arena.head` as Arena, `ctx.hir.items` as HirFile),
  `compiler/driver/stages/objemit.ax` 6 (`ctx.hir.items` ×3,
  `ctx.sess.interner.bytes.head` ×3),
  `compiler/interp/exec/stmt.ax` 1 (`ctx.arena.head` as Arena),
  `compiler/mir/lower/control.ax` 1 (`arena.head` as Arena).
  These files were split out after the task was written and are not in its `paths:`.
  They are allow-listed in `tools/archcheck_rules.txt` with that reason so the rule can land,
  but the acceptance proof below shows they are live bugs, not paperwork.

## Other spellings

- `(p as usize) as *mut Struct` of a field address: none found in compiler/ or std/ (the
  `as usize) as *mut` hits are `*mut u8` byte pointers and slot-pointer helpers).
- `*(address_of(*s) as *const *const u8)` first-field reads: 13 sites
  (`compiler/kernel/interner.ax` ×2, `std/collections/hash_map.ax`, `hash_set.ax`,
  `idtable/id_table.ax`, `std/reflect/mod.ax`, `std/core/fmt.ax`, `std/core/mem.ax`).
  Every one reads the data pointer of a `Str`, a builtin fat pointer whose layout is defined
  by the language, not a sorted user struct. Justified, not changed.

## archcheck INV-LAYER-009

`tools/archcheck.py` now scans `compiler/` and `std/` `.ax` sources for
`address_of[_mut](a.b[.c]) as *(const|mut) Struct` and reports it, with
`member-cast-allow <glob> <chain> : <reason>` entries in `tools/archcheck_rules.txt`
(reason mandatory; an entry covers exactly one file pattern and one chain).
Self-tests: 5 new cases in `tools/tests/archcheck/test_archcheck.py` (bad example flagged,
whole-value forms allowed, allow-listed wanted member allowed, allow-list does not cover
other files, comment/string not flagged). Mutation proof on the real tree: reintroducing
`address_of(thir.interner.arena.head) as *mut Arena` in a scratch file made archcheck exit 1
naming INV-LAYER-009; removed again, `archcheck: 511 files scanned, 0 violations`.
Self-test suite: 60 tests OK.

## Verification

- Build: `build_axiomc.py --stage 3 --seed build/axiomc2` into `build-T799o`:
  FIXED-POINT (O1) OK, sha256 `22b6d0f7dac6d579…`, 7,941,416 bytes.
- No copy arises: MIR of a probe with a 32-byte struct shows `&(*_1)` / `&mut (*_1)` for the
  view forms and `&_2` for the place form, no aggregate copy.
- Byte-identical output: `examples/json_fmt/main.ax` at -O1 compiled by the pre-change
  `build/axiomc2` and by `build-T799o/axiomc2` gives identical 58,088-byte binaries (`cmp`
  clean).
- Smoke in snapshot `build-snap-T799o` with the new compiler: TOTAL 59, PASS 54, FAIL 0,
  SKIP 5. `harness_check.py` OK. Full task gate and memgate are QA's round.
- **Pad-field proof (acceptance) FAILS, and the failure is the blocker:** in the snapshot
  scratch copy, adding `pub aaa_t799o_pad: u64` to `Thir`, `HirFile`, `StrInterner`, `Arena`
  and `DiagSink` (plus the field in their literals) and building stage 3 with the new
  compiler as seed: seed-A builds, but A building B fails with
  `error[AX_LINK_DUPLICATE_SYMBOL]: duplicate symbol: load_word`. The padded compiler
  miscompiles itself, which is exactly the first-field assumption in the 15 lines outside
  `paths:` (build/frontend/objemit/stmt/control). The snapshot was restored clean afterwards
  (pad count back to 0).

## Round 1 (architect unblock 2026-12-29)

Paths were extended with the 5 files above plus `spec/invariants.md`. All 15 remaining
first-field casts are replaced by the whole-value address (`address_of(ctx.hir)`,
`address_of(ctx.sess.interner)`, `address_of_mut(ctm_cache)`, `address_of_mut(ctm_arena)`,
`address_of_mut(ctx.arena)`, `address_of_mut(*arena)` for the `mut_view<Arena>` parameter in
`mir/lower/control.ax`). Their 9 outside-paths allow-list entries are deleted; 4 wanted-member
entries were added for the new lines (`ctx.hir`/`ctx.sess.interner` in build.ax, `ctx.hir` in
frontend.ax, `ctx.arena` in interp/exec/stmt.ax), so the allow-list now holds only wanted-member
lines. The grep now gives 26 lines, every one a wanted member. INV-LAYER-009 entry added to
`spec/invariants.md` (verify: tools/archcheck.py, tools/tests/archcheck; since: T799o).

Verification round 1, in snapshot `build-snap-T799o`:
- archcheck: 511 files scanned, 0 violations; self-test suite 60 tests OK.
- Build stage 3 seeded by `build/axiomc2`: FIXED-POINT (O1) OK, sha256 `cf0804c5bf20e4fa…`,
  7,941,416 bytes.
- **Pad-field proof now passes:** with `pub aaa_t799o_pad: u64` added to `Thir`, `HirFile`,
  `StrInterner`, `Arena` and `DiagSink` (and their literals) in the snapshot scratch copy,
  stage 3 seeded by the new compiler builds itself, FIXED-POINT (O1) OK sha256
  `bd7e7f72c66bd859…`, and smoke with the padded compiler passes (TOTAL 61, PASS 56, FAIL 0,
  SKIP 5). Snapshot then refreshed clean (pad count 0).
- Smoke with the new compiler: TOTAL 60, PASS 55, FAIL 0, SKIP 5. `examples/json_fmt/main.ax`
  at -O1 byte-identical before/after (58,088 bytes, `cmp` clean). `harness_check.py` OK.
- `gatecheck.py --no-run` still reports the pre-existing board issue with the T1000 task id,
  unrelated to this change; no INV-LAYER-009 complaint.

## Files changed
- compiler/backend/session.ax
- compiler/driver/stages/build.ax
- compiler/driver/stages/frontend.ax
- compiler/driver/stages/objemit.ax
- compiler/hir/lower.ax
- compiler/interp/exec/stmt.ax
- compiler/interp/interp.ax
- compiler/interp_opt/session.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/control.ax
- compiler/own_mir_verify/session.ax
- compiler/target/x64/isel.ax
- compiler/typeck_traits/session.ax
- compiler/types/check/profiles.ax
- compiler/types/check/thir_emit.ax
- compiler/types/check/unsafe_check.ax
- compiler/types/typeck.ax
- spec/invariants.md
- tools/archcheck.py
- tools/archcheck_rules.txt
- tools/tests/archcheck/test_archcheck.py
- _workspaces/reports/T799o-report.md

STATUS: COMPLETE round=1
