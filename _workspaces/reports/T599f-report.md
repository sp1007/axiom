# T599f report — the compiler always ends with a message

Continuation of interrupted impl round 0. Verified the dirty tree, fixed what
blocked the build, added the missing tests.

## What was wrong in the dirty tree
- `inst_depth.ax` imported `find_item_by_symbol` from `compiler.types.typeck`;
  it lives in `compiler.types.check.items`. Seed check failed with
  AX_NAME_UNRESOLVED_IMPORT.
- `mono_report_depth` dereferenced `(*sink).arena` outside `unsafe`
  (AX_UNSAFE_REQUIRED).
- axiom0 could not parse `if f(TypeId { v: x }, ...)` (struct literal in an
  if condition) and a line break before `as *mut usize`; parenthesised /
  joined. `axiom0_parse_check` OK after.
- archcheck INV-LAYER-009 on `address_of_mut(ctx.thir.interner)`; added
  `thir_interner_ptr` helper in types.ax.

## Behaviour now
- Array length calling a method in an impl self type: AX_TYPE_ARRAY_SIZE
  "array length cannot call a function or method", help "write the number,
  or a const".
- Growing generic recursion `f<A<T>>`: AX_TYPE_INSTANTIATION_DEPTH (354) at
  the call, chain shortened `f<A<A<A<...>>>>`, limit 128.
- Mutual growing types: AX_TYPE_INSTANTIATION_DEPTH at the field.
- Type containing itself by value: AX_TYPE_CYCLE (355), help Box/view/pointer.
- Legal: recursion through Box, same-type generic recursion, 40 nested
  instances — all compile.
- Out of memory: AX_ICE_OUT_OF_MEMORY message with size and `--low-memory`
  hint, exit 3, text built without allocation (arena + checked heap_alloc).
- SPEC-04 proposal: instantiation nesting depth limit 128 (nesting, not
  instance count), error AX_TYPE_INSTANTIATION_DEPTH at the growing call.

## Verification (snapshot build-snap-T599f, Linux, -j2)
- FIXED-POINT (O1) OK b3598c44… (axiomc2 == axiomc3).
- Targeted `compiler_ends out_of_memory`: TOTAL 6 PASS 6 FAIL 0.
  OOM script: ulimit -v 96/112 MB -> message + exit 3; 128 MB enough.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only.
- archcheck: 519 files, 0 violations. axiom0_parse_check OK.
- Not checked on Linux: Windows job-object OOM leg; full taskgate/memgate
  left to QA. Direct `heap_alloc` callers outside this task's paths still
  exist (driver/opts, elf, artifact); arena and pipeline paths are checked.

## Fix round 1 (QA memgate FAIL)

Cause: `inst_depth.ax` allocated its four hash tables (symbol table, growth
graph, by-value graph, function graph) at a fixed 16384 buckets x 8 bytes =
128 KiB each, in the THIR interner arena, which stays live and counted for
the whole compile: +524288 of the +543806 thir-arena bytes on b1_hello
(16778 -> 560584 at the typeck stage), the rest nodes/edges/SCC arrays and
per-round member-type lists. Same fixed cost on every workload, hence
b2 +6.5 %, b3 +3.0 %, b4 +7.2 % arenas.

Fix, only `compiler/types/check/inst_depth.ax`: graph storage is scratch in
a local arena (8 KiB chunks) destroyed when each check ends (diagnostics are
copied to the sink arena); hash tables are sized to the program (twice the
expected entry count: ADTs, (ADT, parameter) pairs, (function/impl,
parameter) pairs; 64..16384 buckets); member types are iterated by index
instead of materialising a list per item per fixpoint round. No cap or
baseline changed, semantics unchanged.

Measured (Linux, memgate corpus small, --runs 2, compiler built stage 2/3
from the T599f snapshot plus this fix, FIXED-POINT (O1) OK 65b3efc3...;
the shared tree was not built because T655 was editing it concurrently):
MEMGATE PASS, all 5 workloads. b1_hello arenas 679602 -> 135796 bytes
(baseline 134790, +0.7 %), heap_peak 1688351 -> 901635 (baseline 900955,
+0.1 %); b2 arenas 12199694 -> 11633162 (+1.5 % vs baseline, the residual
is pre-existing: the pre-T599f compiler measures 11633042); b3 18726235 ->
18182429 (+0.0 %); b4 9163603 -> 8618515 (+0.8 %), heap_peak back to
baseline. Targeted `compiler_ends out_of_memory` 6/6 PASS, smoke 56 PASS /
0 FAIL / 5 windows-only SKIP, archcheck 0 violations, axiom0_parse_check OK.
Full taskgate left to QA.

## Files changed
- compiler/diag/code.ax
- compiler/diag/emitter.ax
- compiler/diag/format.ax
- compiler/diag/ux2/mod.ax
- compiler/driver/pipeline.ax
- compiler/kernel/arena.ax
- compiler/traits/mono.ax
- compiler/types/check/coercion.ax
- compiler/types/check/inst_depth.ax
- compiler/types/check/items.ax
- compiler/types/derive_check.ax
- compiler/types/layout.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- spec/diagnostics.md
- tests/build/out_of_memory/check_out_of_memory.py
- tests/build/out_of_memory/out_of_memory.test
- tests/ui/compiler_ends/arrlen_err.ax
- tests/ui/compiler_ends/growing_err.ax
- tests/ui/compiler_ends/legal_recursion.ax
- tests/ui/compiler_ends/mutual_growing_err.ax
- tests/ui/compiler_ends/type_cycle_err.ax
- tests/selfhost/traits/qa_traits_solver_mono.ax.in

STATUS: COMPLETE round=1
