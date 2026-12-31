# T674 report — WASM32 TargetDesc/ABI, CFG structuring, stackification

## Summary
New `compiler.abi.wasm32` (SPEC-86 AXS-WASM-002/004/019/020/021):
CallConv.Wasm classification over the declarative table row — scalars
direct as typed values, i128/u128 parameters as (lo, hi) i64 pairs,
i128/aggregate returns via hidden sret i32, aggregate parameters by
pointer to a caller shadow-stack copy, ZST omitted, v128 direct only with
+simd128 (indirect otherwise), illegal shapes ABI_BAD_PARAM. Shadow-stack
frame sizing (16-byte alignment, leaf = 0), slot offsets, prologue kinds,
variadic promotion/packing, call_indirect slot-0-null rule, baseline
feature legality (atomics requires bulk_memory).

New `compiler.target.wasm32.isel` (AXS-WASM-011..018): deterministic RPO
(terminator-order tie-break), Cooper-Harvey-Kennedy idom, natural-loop
header and forward-merge detection, irreducible multi-entry detection
returning an IRR_DISPATCH plan with the $irr_state entry count, structured
emission (block/loop/br/br_if/br_table/return/unreachable) in topological
forward-edge order with balanced scopes (`wasm_plan_balanced`), cycle-safe
PHI parallel-copy sequentialization with scratch on cycles, single-use SSA
stackification decisions with side-effect barriers, typed local coloring
(per-ValType linear scan, disjoint-interval sharing), br_table density
strategy (≥4 cases, ≥0.40), division pre-check mask (signed div AND rem),
memarg alignment, simd/atomics feature gates.

## Tests
- `tests/mc/wasm32_stackify`: oracle assembles the real modules with the
  probe and runs interp / -O0 / -O1 --verify-each for parity. Probe covers
  ABI positive/negative, shadow stack, variadics, diamond/loop/switch/
  irreducible/bad CFGs, PHI swap cycle + chain, stackify decisions, local
  coloring, switch/div/memarg/feature gates.
- Targeted in snapshot: `mc/wasm32_stackify` PASS 1/1, WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 1
  (pre-existing smoke pick, not this task).
- archcheck: 523 files, 0 violations. `axiom0_parse_check` OK.

## Not verified / limits
- Binary .wasm encoding, verify_wasm operand-stack typing, linker and
  std.sys.wasi are T675 (out of scope); this emits the structured plan.
- Modules are not yet wired into the driver bundle (no importer), so
  `tests/perf/memory/stage1_stubs.txt` needs no re-record; wiring is the
  encoder/driver task. Selfhost bundle registration
  (tests/selfhost/generated-files.txt, .gitignore) is outside T674 paths,
  so no selfhost bundle was added; the mc oracle covers the modules.
- CFG structuring is capped at 32 blocks / 192 plan ops per function
  (WASM_STRUCT_OVERFLOW/BAD_CFG reported, never mis-emitted); widening is
  follow-up work when the encoder lands.
- No MIR/HIR shape change, so tests/conformance/p15 not required.
- Windows leg not run locally; CI decides. No OS-dependent test added.

## Files changed
- compiler/abi/wasm32/mod.ax
- compiler/target/wasm32/isel/mod.ax
- tests/mc/wasm32_stackify/wasm32_stackify.test
- tests/mc/wasm32_stackify/wasm32_stackify_oracle.py
- tests/mc/wasm32_stackify/wasm32_stackify_probe.ax.in

STATUS: COMPLETE round=0
