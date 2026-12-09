# T514a report — freestanding image emits unreachable `std.future.trace_poll`

## Root cause (with evidence)
The `<std>` helper emission pass in `compiler/driver/pipeline.ax` (`pipe_mark_body_std_refs` →
`pipe_std_sym_mark_op`, ~line 7806) treats `op.constant.sym.v` of EVERY `MIR_OP_CONST` operand as a SymbolId. For the
type-argument builtins (`needs_drop<T>`, `drop_in_place<T>`, `size_of/align_of<T>`, `ptr_add/ptr_sub/ptr_copy*/
ptr_write_bytes<T>`) the MIR builder (`compiler/mir/builder.ax` ~13234 and ~10768) stores the **TypeId of `T`** in
`constant.sym`/`constant.val` of the callee constant (`kind = MIR_CONST_INT`, `ty` = the `TY_BUILTIN_*` type); the LIR
builder reads it back with `const_sym_v` as a type. So a TypeId equal to the SymbolId of some std function marks that
function reachable. The hash table itself (`pipe_std_sym_insert` / `_is_hit`) is correct.

Evidence (instrumented copy of the bundle, `build-T514a/dbg`, not committed) on the QA repro:
- bodies walked: `_start`, `T$drop` (0x70000001), `Del.free` (0x80000001), ForeignBox instances (0x1d2, 0x1d3);
- the only std mark: `M 00000039`, then `E 00000039` / span start `0x1bb` = `std/future/mod.ax:14 pub fn trace_poll`;
- `inspect --emit=mir` of the repro: `_12: type#57` is `T` — TypeId 57 == SymbolId 57 of `trace_poll`.
`ForeignBox<T, A>.drop` calls `needs_drop<T>()` and `drop_in_place<T>(self.ptr)`; their callee constants carry 57.
This explains the name/layout dependence: any edit that shifts TypeIds or std symbol numbering (even comment text
that makes the loader pull another std module — the word `print` in the repro's header suppressed the bug) moves the
collision. The old compiler emits `trace_poll` for the repro and six `std.future` trace helpers for the sweep test.

## Fix (`compiler/driver/pipeline.ax`, emission-set code only)
In the emission-set code only: `pipe_std_sym_mark_op` skips a constant whose type is a type-argument builtin
(new `pipe_const_is_type_arg_builtin(ti, c)`); `pipe_mark_body_std_refs` / `pipe_std_sym_mark_op` get the
`TypeInterner` (`ctx.thir.interner`). Emission then follows the real call graph; real function constants
(`MIR_CONST_FN`, host-builtin syms used by `via_host`) are untouched, so hosted `trace_poll` users still link.
The fix cannot live in `compiler/link/**`: all functions are in one `.text` section of one object, so link GC cannot
strip `trace_poll` and the undefined `__ax_host_print` relocation is real.

Round 0 first stopped as `BLOCKED needs-paths compiler/driver/pipeline.ax` (file was under `locks:`); the
orchestrator moved it to `paths:` and the patch below was applied unchanged:

```diff
diff --git a/compiler/driver/pipeline.ax b/compiler/driver/pipeline.ax
index 5ef18a0a..c0ebb021 100644
--- a/compiler/driver/pipeline.ax
+++ b/compiler/driver/pipeline.ax
@@ -162,6 +162,15 @@ use compiler.types.types.TY_STRUCT
 use compiler.types.types.TY_ENUM
 use compiler.types.types.TY_VIEW
 use compiler.types.types.TY_MUT_VIEW
+use compiler.types.types.TY_BUILTIN_NEEDS_DROP
+use compiler.types.types.TY_BUILTIN_DROP_IN_PLACE
+use compiler.types.types.TY_BUILTIN_SIZE_OF
+use compiler.types.types.TY_BUILTIN_ALIGN_OF
+use compiler.types.types.TY_BUILTIN_PTR_ADD
+use compiler.types.types.TY_BUILTIN_PTR_SUB
+use compiler.types.types.TY_BUILTIN_PTR_COPY
+use compiler.types.types.TY_BUILTIN_PTR_COPY_NONOVERLAPPING
+use compiler.types.types.TY_BUILTIN_PTR_WRITE_BYTES
 use compiler.types.types.CONST_INT
 use compiler.types.types.CONST_FLOAT
 use compiler.types.types.CONST_STR
@@ -193,6 +202,7 @@ use compiler.traits.mono.mono_engine_init
 use compiler.typeck_traits.session.session_typeck_and_seed_mono
 use compiler.mir.mir.MirBody
 use compiler.mir.mir.MirOperand
+use compiler.mir.mir.MirConst
 use compiler.mir.mir.MIR_LOCAL_CONST
 use compiler.mir.mir.MIR_LOCAL_STATIC
 use compiler.mir.mir.MIR_LOCAL_TLS
@@ -7803,10 +7813,33 @@ fn pipe_std_sym_mark_val(cap: usize, keys: *mut u32, hit: *mut u8, sym_v: u32) {
     }
 }
 
-fn pipe_std_sym_mark_op(cap: usize, keys: *mut u32, hit: *mut u8, op: view<MirOperand>) {
+// T514a (SPEC-52 AXS-FRE-021 item 4, ADR-0058 D4): true when the constant `c` is the callee of a type-argument
+// builtin (`needs_drop<T>`, `drop_in_place<T>`, `size_of<T>`, `align_of<T>`, `ptr_add/ptr_sub/ptr_copy*/
+// ptr_write_bytes<T>`). The MIR builder stores the TypeId of `T` in `c.sym`/`c.val` of such a callee (the LIR builder
+// reads it back with `const_sym_v`), so `c.sym` is not a SymbolId: treating it as one marked an unrelated std
+// function whose symbol number equals the TypeId reachable (e.g. `std.future.trace_poll` in a freestanding image
+// that drops a `ForeignBox<T, A>`, whose drop glue calls `needs_drop<T>()` / `drop_in_place<T>()`).
+fn pipe_const_is_type_arg_builtin(ti: *const TypeInterner, c: view<MirConst>) -> bool {
+    if (ti as usize) == 0 || c.ty.v == 0u32 {
+        return false;
+    }
+    let t = unsafe { type_get(view(*ti), TypeId { v: c.ty.v }) };
+    if (t as usize) == 0 {
+        return false;
+    }
+    let k = unsafe { (*t).kind };
+    k == TY_BUILTIN_NEEDS_DROP || k == TY_BUILTIN_DROP_IN_PLACE || k == TY_BUILTIN_SIZE_OF ||
+        k == TY_BUILTIN_ALIGN_OF || k == TY_BUILTIN_PTR_ADD || k == TY_BUILTIN_PTR_SUB ||
+        k == TY_BUILTIN_PTR_COPY || k == TY_BUILTIN_PTR_COPY_NONOVERLAPPING || k == TY_BUILTIN_PTR_WRITE_BYTES
+}
+
+fn pipe_std_sym_mark_op(cap: usize, keys: *mut u32, hit: *mut u8, ti: *const TypeInterner, op: view<MirOperand>) {
     if op.kind != MIR_OP_CONST {
         return;
     }
+    if pipe_const_is_type_arg_builtin(ti, view(op.constant)) {
+        return;
+    }
     pipe_std_sym_mark_val(cap, keys, hit, op.constant.sym.v);
 }
 
@@ -7829,7 +7862,7 @@ fn pipe_std_sym_is_hit(cap: usize, keys: *mut u32, hit: *mut u8, sym_v: u32) ->
     false
 }
 
-fn pipe_mark_body_std_refs(cap: usize, keys: *mut u32, hit: *mut u8, body: *const MirBody) {
+fn pipe_mark_body_std_refs(cap: usize, keys: *mut u32, hit: *mut u8, ti: *const TypeInterner, body: *const MirBody) {
     if (body as usize) == 0 || cap == 0 {
         return;
     }
@@ -7857,17 +7890,17 @@ fn pipe_mark_body_std_refs(cap: usize, keys: *mut u32, hit: *mut u8, body: *cons
             if (unsafe { (*st).kind }) == MIR_STMT_ASSIGN {
                 let rvk = unsafe { (*st).rvalue.kind };
                 if rvk == MIR_RVALUE_USE || rvk == MIR_RVALUE_CAST || rvk == MIR_RVALUE_UNARY_OP {
-                    pipe_std_sym_mark_op(cap, keys, hit, unsafe { view((*st).rvalue.use_op) });
+                    pipe_std_sym_mark_op(cap, keys, hit, ti, unsafe { view((*st).rvalue.use_op) });
                 } else if rvk == MIR_RVALUE_BINARY_OP {
-                    pipe_std_sym_mark_op(cap, keys, hit, unsafe { view((*st).rvalue.lhs) });
-                    pipe_std_sym_mark_op(cap, keys, hit, unsafe { view((*st).rvalue.rhs) });
+                    pipe_std_sym_mark_op(cap, keys, hit, ti, unsafe { view((*st).rvalue.lhs) });
+                    pipe_std_sym_mark_op(cap, keys, hit, ti, unsafe { view((*st).rvalue.rhs) });
                 } else if rvk == MIR_RVALUE_AGGREGATE {
                     let ops = unsafe { (*st).rvalue.operands };
                     let oc = unsafe { (*st).rvalue.operand_count };
                     let mut oi: usize = 0;
                     while oi < oc && (ops as usize) != 0 {
                         let op = unsafe { mir_op_at(ops, oi) };
-                        pipe_std_sym_mark_op(cap, keys, hit, unsafe { view(*op) });
+                        pipe_std_sym_mark_op(cap, keys, hit, ti, unsafe { view(*op) });
                         oi = oi + 1;
                     }
                 }
@@ -7875,13 +7908,13 @@ fn pipe_mark_body_std_refs(cap: usize, keys: *mut u32, hit: *mut u8, body: *cons
             s = s + 1;
         }
         if (unsafe { (*bb).has_terminator }) && (unsafe { (*bb).terminator.kind }) == MIR_TERM_CALL {
-            pipe_std_sym_mark_op(cap, keys, hit, unsafe { view((*bb).terminator.func) });
+            pipe_std_sym_mark_op(cap, keys, hit, ti, unsafe { view((*bb).terminator.func) });
             let args = unsafe { (*bb).terminator.args };
             let ac = unsafe { (*bb).terminator.arg_count };
             let mut ai: usize = 0;
             while ai < ac && (args as usize) != 0 {
                 let aop = unsafe { mir_op_at(args, ai) };
-                pipe_std_sym_mark_op(cap, keys, hit, unsafe { view(*aop) });
+                pipe_std_sym_mark_op(cap, keys, hit, ti, unsafe { view(*aop) });
                 ai = ai + 1;
             }
         }
@@ -8157,10 +8190,11 @@ fn driver_emit_objmodel_filtered_ex(
                 pipe_std_sym_insert(std_sym_cap, std_sym_keys, unsafe { (*sc_it).symbol.v });
                 sci = sci + 1;
             }
+            let std_ti = unsafe { ptr_from_mut(mut_view(ctx.thir.interner)) as *const TypeInterner };
             let mut bi: usize = 0;
             while bi < fn_count {
                 let b_ptr = unsafe { *pipe_mir_body_ptr_at(bodies_buf, bi) };
-                pipe_mark_body_std_refs(std_sym_cap, std_sym_keys, std_sym_hit, b_ptr as *const MirBody);
+                pipe_mark_body_std_refs(std_sym_cap, std_sym_keys, std_sym_hit, std_ti, b_ptr as *const MirBody);
                 bi = bi + 1;
             }
             // ADR-0048 / ADR-0002 §3 (T423h): a call of the host intrinsic `X` (a `std.core.host` item, its body
@@ -8196,7 +8230,7 @@ fn driver_emit_objmodel_filtered_ex(
                                 *pipe_mir_body_ptr_at(bodies_buf, fn_count) = sbody;
                             }
                             pipe_items_tab_insert(items_tab_cap, items_tab_keys, items_tab_vals, sit as *const HirItem, fn_count);
-                            pipe_mark_body_std_refs(std_sym_cap, std_sym_keys, std_sym_hit, sbody as *const MirBody);
+                            pipe_mark_body_std_refs(std_sym_cap, std_sym_keys, std_sym_hit, std_ti, sbody as *const MirBody);
                             fn_count = fn_count + 1;
                             added_std = true;
                         }
```

## Verification (scratch compiler = axiomc1-built bundle of HEAD + patch, `build-T514a/fix/fixc.exe`)
- `tests/link/freestanding_reachability/reachability_oracle.py`: `FREESTANDING-REACHABILITY ok (6 freestanding images, 1 hosted object)`;
  with the unpatched `axiomc1` it FAILS (repro, renamed variant, sweep: `AX_LINK_UNDEFINED_SYMBOL __ax_host_print`).
- Native runs with the patched compiler: all 6 freestanding programs exit 42, hosted program exits 0 and prints the trace.
- Interp (`run --profile freestanding`): all 6 exit 42; hosted prints the expected stdout.
- `tests/std/freestanding_core/zero_os_imports_oracle.py`: `ZERO-OS-IMPORTS ok (32 modules audited, 4 images)`.
- `tests/link/freestanding/freestanding_image_oracle.py`: `FREESTANDING-IMAGE-ORACLE ok`.
- Still to do after resume: real `build_axiomc.py --out build-T514a/build` with the patch, axtest (`-j 2`) on
  `tests/link/**`, `tests/std/freestanding_core`, run/async/oracle_trace, smoke + affected selfhost link groups.

## Verification (real build, `build-T514a/build/axiomc2.exe`, sha256 892f0050d66f8f00, fixed point B==C OK, stage0 guard OK)
- `axtest -j 2 link/ std/freestanding_core run/async/oracle_trace e11_4_async freestanding run/basic`:
  TOTAL 205 PASS 202 FAIL 0 SKIP 3 (includes `link/freestanding_reachability/**`, `link/freestanding/**`,
  `std/freestanding_core/zero_os_imports.test`, hosted `trace_poll` users in run/async/oracle_trace and e11_4_async).
- `axtest -j 2 --smoke`: TOTAL 59 PASS 59 FAIL 0.
- `axtest -j 2 selfhost/link/ selfhost/obj_link_driver/ selfhost/driver/`: TOTAL 25 PASS 25 FAIL 0.
- Note: the main tree also held other tasks' uncommitted edits (compiler/diag, compiler/own, compiler/verify) when this
  build ran; the QA gate must rebuild in the snapshot.

## Tests added (under `paths:`)
- `foreign_box_drop_repro.ax` — QA repro (fails on old compiler).
- `foreign_box_renamed_pool.ax` — names variant (`Obj`/`Pool`, other module, `free` with body; fails on old compiler).
- `foreign_box_layout_free_order.ax`, `foreign_box_layout_two_owners.ax` — layout variants (TypeId-shifting pads, two owners).
- `alloc_box_vec_in_drop.ax` — `AllocBox` + `VecIn` + `ForeignBox` with a Drop type.
- `type_arg_builtin_sweep.ax` — collision sweep: 240 `[k]u8` types through every type-argument builtin
  (old compiler emits 6 `std.future` trace helpers and fails to link).
- `hosted_trace_poll_still_links.ax` — hosted program that calls `trace_poll`/`trace_suspend`/`trace_wake` still links and prints.
- `reachability_oracle.py` + `reachability.test` — builds each freestanding image, checks empty import dir/IAT, exit 42,
  and that the `--emit obj` COFF symbol table has no `trace_*` and no `__ax_host_*`; checks the hosted object still
  defines `trace_poll` and references `__ax_host_print`.

## Follow-ups (architect)
1. **Std module loading depends on comment text.** The on-demand std/host-provider loader in
   `compiler/driver/pipeline.ax` scans raw source text (e.g. `pipe_sv_contains_ident`, the `use std.` / `host.X`
   scans), so identifiers inside `//` comments change which std modules are loaded and therefore the SymbolId/TypeId
   numbering. Reproduced: adding a header comment containing the word `print` to the T514 QA repro changed the
   numbering enough that the (pre-fix) collision disappeared; removing that one word brought it back. After T514a no
   known miscompile depends on it, but it violates determinism-by-source-semantics (comments must not change the
   program) and makes layout-dependent bugs hard to reproduce. Proposed: scan the token stream (or the parsed
   `use` items / resolved paths) instead of raw text, plus a test that a comment-only edit leaves `--emit obj`
   byte-identical. Owner: driver (frontend/backend), new task.

## Files changed
- compiler/driver/pipeline.ax
- tests/link/freestanding_reachability/foreign_box_drop_repro.ax
- tests/link/freestanding_reachability/foreign_box_renamed_pool.ax
- tests/link/freestanding_reachability/foreign_box_layout_free_order.ax
- tests/link/freestanding_reachability/foreign_box_layout_two_owners.ax
- tests/link/freestanding_reachability/alloc_box_vec_in_drop.ax
- tests/link/freestanding_reachability/type_arg_builtin_sweep.ax
- tests/link/freestanding_reachability/hosted_trace_poll_still_links.ax
- tests/link/freestanding_reachability/reachability_oracle.py
- tests/link/freestanding_reachability/reachability.test

STATUS: COMPLETE round=0
