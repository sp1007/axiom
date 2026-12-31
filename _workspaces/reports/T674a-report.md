# T674a — WASM32 structuring jumps to the wrong block and refuses a plain `if`

## Summary
Rewrote `wasm_structure` as recursive region emission and fixed the four
review findings plus overflow reporting:

1. **Wrong jump**: a conditional whose then arm is emitted next now
   branches to the else arm with the new `WASM_OP_BR_IF_NOT` (encoder:
   `i32.eqz` + `br_if`), instead of an unconditional `BR` to the else arm.
2. **Plain `if` refused**: `wasm_rpo` now explores DFS children one at a
   time in terminator order; marking successors seen when pushed visited
   a merge before the arm reaching it and was not a post-order.
3. **Two cycles, one scratch**: `wasm_sequentialize_copies` allocates one
   scratch local per disjoint cycle (`scratch_dsts`/`scratch_count`);
   readers of a saved dst read its scratch. Duplicate or negative
   destinations and `count > 16` report `status`, never an empty plan.
4. **Switch**: `WasmCfg` carries up to 8 arms per block including the
   default (`wasm_cfg_set_switch`); the plan emits one
   `WASM_OP_BR_TABLE_ARM` per case in order, each with its successor and
   branch depth.
5. **Overflow**: block count > 32, switch arms > 8, plan ops > 512,
   copies > 16 and locals > 32 all report `WASM_STRUCT_OVERFLOW` with an
   empty plan; unknown local value types report `WASM_STRUCT_BAD_CFG`.
   The fixed caps remain (32 blocks / 512 ops / 32 values / 16 copies /
   8 switch arms); no task currently removes them, and real functions
   over 32 blocks get an error until a growing-storage task lands.

Structuring algorithm: a chain of blocks is emitted until control reaches
a stop block (a merge or loop exit whose block scope an enclosing
construct opened), a loop-header scope, or a return. Merge scopes are
opened by the innermost loop containing the merge (function entry when
none; a merge that is itself a loop header belongs to the loop outside
it), merge bodies are emitted in RPO order after the region reaching
them, loop exits get block scopes around the loop, and fallthrough out
of a loop construct is `unreachable`. The algorithm was validated in a
Python model against the same exhaustive and random graph sets before
porting.

## Verification (snapshot `build-snap-T674a`, Linux, `-j 2`)
- `tests/mc/wasm32_stackify` targeted: TOTAL 2 PASS 2 FAIL 0 SKIP 0,
  WEAK-NATIVE 0. The new `wasm32_exhaust` test simulates the plan
  against the graph and prints:
  `cfgs 70041 reducible-refused 0 irreducible-accepted 0 unbalanced 0 wrong-target 0`,
  `switch-cfgs 44569 bad 0` (every graph up to 3 blocks with 3-arm
  switches), `random-cfgs 300 bad 0` (reducible graphs of 5–30 blocks,
  fixed seed, switches of 3–5 arms), `copies 256 wrong 0`.
  Reducibility is judged by a separate dominance reference
  (reachability with one block removed), so irreducible graphs are
  refused only for the AXS-WASM-014 reason.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 1.
- `tools/archcheck.py`: 525 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T674a`: OK.
- Not verified: Windows leg (CI decides), `.wasm` encoding (T675),
  functions over the fixed caps above (reported as overflow).

## Files changed
- `compiler/target/wasm32/isel/mod.ax`
- `tests/mc/wasm32_stackify/wasm32_stackify_probe.ax.in`
- `tests/mc/wasm32_stackify/wasm32_exhaust_probe.ax.in`
- `tests/mc/wasm32_stackify/wasm32_exhaust_oracle.py`
- `tests/mc/wasm32_stackify/wasm32_exhaust.test`

STATUS: COMPLETE round=0
