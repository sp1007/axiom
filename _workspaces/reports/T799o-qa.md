# T799o QA

## Round 1

Gate in snapshot `build-snap-T799o` (HEAD 8680bab8 + the 25 changed files), compiler
`build-T799o-r1/axiomc2` sha256 `cf0804c5…`, Linux, python3, -j 2. Report last line
`STATUS: COMPLETE round=1`; `taskctl.py changes T799o` exit 0, no REFUSED.

### Grep and allow-list
The acceptance grep gives 26 lines, every one a wanted member
(`thir.interner.arena`/`ctx.arena`/`interner.arena` as `*mut Arena`, `ctx.hir` as
`*const HirFile`, `ctx.sess.interner` as `*const StrInterner`, `self.data` as `*mut T` in
std/sync). All 13 `member-cast-allow` entries in `tools/archcheck_rules.txt` carry a reason
and cover exactly one file + chain; no outside-paths entries remain.
`python3 tools/archcheck.py`: 511 files scanned, 0 violations. Self-test suite: 60 tests OK.

### Mutation (INV-LAYER-009 has teeth)
Inserted `address_of(thir.interner.arena.head) as *mut Arena` into a scratch
`compiler/qa_t799o_probe.ax` in the snapshot: archcheck exit 1 naming INV-LAYER-009 and the
chain; removed it, archcheck back to 511 files / 0 violations.

### Full task gate
`python3 tools/taskgate.py --task T799o --compiler build-T799o-r1/axiomc2 --build-dir
build-T799o-r1 --exclude-requires axiom0-internal -j 2`: planned 1137 ids (affected 1119,
smoke 33, 47 selfhost), axtest TOTAL 2141 PASS 1713 FAIL 28 SKIP 400, archcheck clean,
smoke-check OK, tool self-tests PASS (archcheck 60, taskgate 59), **memgate PASS**
(b1 rss 6.6/6.8 ≤ 32, b2 23.3 ≤ 64, b3 51.5 ≤ 128, b4 47.3 ≤ 192; arenas +0.0% vs baseline).
Gate exit 1 only because 16 ids fail outside `_workspaces/baseline-failures.txt`:
12 selfhost bundles (`backend/qa_backend_native`, `drop/qa_drop_all`, `hir/qa_hir_all`,
`interp_opt/qa_interp_opt_native`, `lir/qa_lir_from_ax`, `lir/qa_lir_from_mir_and_seam`,
`mir/qa_mir_builder_and_drop`, `mir/qa_mir_text_roundtrip`,
`own_mir_verify/qa_own_mir_diff_native`, `typeck_traits/qa_typeck_traits_all`,
`types/qa_types_exhaust`, `types/qa_types_layout`) whose native/native-O1 legs build a
bundle containing `@link("kernel32")`, rejected on x86_64-linux with
`AX_TARGET_UNSUPPORTED_OP`, plus 4 `link/` gnu-ld ids (`dll/gnu_ld_run`,
`dll/qa_t431_tls_and_std_reachability_bounds`, `dll/rt_tls_and_std_reachability`,
`gnu_ld_t504/gnu_ld_t504`). This is the T651r/T651s class of Linux gate gap, first selected
by this task's wide affected set; these groups have no windows-only mode patterns yet.
Proof they are pre-existing: the same 16 ids with the pre-change compiler
(`~/workspace/axiom/build/axiomc2`) give TOTAL 36 PASS 8 FAIL 28 — exactly the gate's
28 failing legs, same `@link` errors. Per gate protocol, failures identical at HEAD are
reported for the architect and do not fail this task.

### Pad-field proof (acceptance)
In the snapshot scratch copy, added `pub aaa_t799o_pad: u64` to `Thir`, `HirFile`,
`StrInterner`, `Arena` (kernel and std copies) and `DiagSink`, plus the field in every
literal. `build_axiomc.py --stage 3 --seed build-T799o-r1/axiomc2`: FIXED-POINT (O1) OK,
sha256 `bd7e7f72…` (matches the impl round-1 padded build), peak 852.5 MB. Smoke with the
padded compiler: TOTAL 60 PASS 55 FAIL 0 SKIP 5. Snapshot sources restored afterwards
(pad count 0, archcheck 0 violations). Before this task the same proof miscompiled the
self-build (`AX_LINK_DUPLICATE_SYMBOL: load_word`, impl round 0).

### Byte-identical output, smoke, harness
`examples/json_fmt/main.ax` at -O1: pre-change and new compiler both 58,088 bytes, `cmp`
clean. Smoke with the new compiler: TOTAL 61 PASS 56 FAIL 0 SKIP 5. `harness_check.py` OK.
INV-LAYER-009 entry present in `spec/invariants.md` with verify/since.

## Follow-ups for the architect
1. The 16 pre-existing Linux failures above need windows-only mode patterns with reasons
   (native/native-O1 legs of the 12 selfhost bundles, lifting task T659 as in T651r/T651s;
   the 4 link/gnu-ld ids classified likewise) or Linux fixes — otherwise every gate whose
   affected set reaches these compiler modules stays red on Linux.
2. Windows CI after push remains the final proof for the native legs.

## Files changed
- (none in the main tree; QA probes stayed in the snapshot)

VERDICT: PASS round=1
