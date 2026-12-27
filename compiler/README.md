# Axiom Compiler (`compiler/`)

The self-hosted `axiomc` compiler is written in Axiom and compiles itself and user programs directly to native Windows x64 PE32+ binaries (`.exe`, `.dll`, `.lib`), relocatable COFF objects (`.obj`), and `.axlib`/`.axmod` module artifacts with zero external assembler, linker, or C runtime dependencies.

The canonical specifications, Architecture Decision Records (`spec/decisions/ADR-*`), and phase roadmap live in [`../spec/INDEX.md`](../spec/INDEX.md) and [`../spec/ROADMAP.md`](../spec/ROADMAP.md). Module dependency boundaries are enforced mechanically by [`../tools/archcheck.py`](../tools/archcheck.py) using [`../tools/archcheck_rules.txt`](../tools/archcheck_rules.txt).

---

## 1. Pipeline Order

```text
source (compiler/source)
  -> lex (compiler/lex)
  -> parse (compiler/syntax)
  -> resolve (compiler/resolve)
  -> HIR (compiler/hir)
  -> typeck / traits (compiler/types, compiler/traits)
  -> THIR (compiler/types)
  -> own / cap (compiler/own)
  -> MIR build + drop + async lowering (compiler/mir)
  -> verify (compiler/verify)
  |-> interp (compiler/interp)          [MIR interpreter / comptime]
  `-> opt (compiler/opt)                [-O1 / OptIR / MemorySSA]
        -> LIR + ABI (compiler/lir, compiler/abi)
        -> x64 ISel / regalloc / encode (compiler/target/x64, compiler/backend)
        -> obj (compiler/obj)
        -> link (compiler/link)
```

---

## 2. Core vs Session-Layer Rule

Modules under `compiler/` are split into **core** modules and **session layers** (see [`ADR-0054`](../spec/decisions/ADR-0054-external-review-remediation.md)):

- **Core module**: Holds the data structures and algorithm with no driver or `CompilerSession` state.
- **Session layer**: Wires one or more core modules into `CompilerSession` (source database, string interner, diagnostic sink, arena/driver plumbing) and re-exports the core public API for the driver and tests. Every session layer's `mod.ax` carries a header comment naming its core module(s).

### The 9 Session-Layer Pairs

| Session Layer | Core Module(s) | Wiring Responsibility |
|---|---|---|
| `compiler/kernel_source_diag/` | `kernel`, `source`, `diag` | Defines `CompilerSession` and wires source-file registration, line/col lookup, and diagnostic emission |
| `compiler/lexer/` | `lex` | Wires file/virtual-file lexing and token rendering into `CompilerSession` |
| `compiler/parser/` | `syntax` | Wires `ax_parse` and AST rendering into `CompilerSession` |
| `compiler/resolve_hir/` | `resolve`, `hir` | Wires name resolution, std prelude loading, and HIR lowering/rendering into `CompilerSession` |
| `compiler/typeck/` | `types` | Wires type checking and THIR lowering/rendering into `CompilerSession` |
| `compiler/typeck_traits/` | `traits` | Wires trait solving and monomorphization seeding into `CompilerSession` |
| `compiler/own_mir_verify/` | `own`, `mir`, `verify` | Wires ownership/capability/unsafe checks, MIR lowering, drop elaboration, and MIR verification into `CompilerSession` |
| `compiler/interp_opt/` | `interp`, `opt` | Wires MIR comptime evaluation, `-O0`/`-O1` optimization, and MIR interpretation into `CompilerSession` |
| `compiler/obj_link_driver/` | `obj`, `link`, `driver` | Wires COFF object emission, PE32+ linking, and `axiomc_main` CLI dispatch |

---

## 3. Module Map (All 45 Directories under `compiler/`)

Layers in the table below follow [`tools/archcheck_rules.txt`](../tools/archcheck_rules.txt) (`kernel -> source -> diag -> lex -> syntax -> resolve -> hir -> types -> traits -> mir -> own -> verify -> interp|opt -> lir -> abi -> target/x64 -> obj -> link -> driver`, plus `backend` and Architecture 2.0 / tooling subsystems).

| Directory | Role | Main Entry Function / Type | Layer (`archcheck_rules.txt`) | Kind |
|---|---|---|---|---|
| `compiler/abi/` | Target ABI classification, Win64 calling convention, ABI fingerprinting | `abi_loc_reg`, `abi_loc_stack` | `abi` | Core |
| `compiler/ai_query/` | Semantic query interface for AI/IDE fact extraction | `ai_fact_domain_str` | `driver` (tooling) | Core |
| `compiler/artifact/` | `.axmi` module interface & binary container serialization | `axmeta_serialize`, `axmi_hasher_new` | `obj` / `link` | Core |
| `compiler/backend/` | Backend session helpers & machine-IR peephole passes | `backend_report_ice` | `target/x64` / `driver` | Session / Core |
| `compiler/build/` | Build graph, manifest, cache, workspace & sandboxed execution | `build_action_kind_name`, `build_event_kind_name` | `driver` (build) | Core |
| `compiler/component/` | Component interface fingerprints & ABI verification | `interface_fingerprint_zero`, `comp_diag_code_name` | `link` / `driver` | Core |
| `compiler/diag/` | Diagnostic codes, `DiagSink`, `DiagBuffer`, human/JSON formatters | `diag_new`, `diag_sink_new`, `diag_buf_new` | `diag` | Core |
| `compiler/docgen/` | Documentation extraction & contract model | `doc_param_contract_empty` | `driver` (tooling) | Core |
| `compiler/driver/` | CLI option parsing, stage orchestration, subcommand dispatch | `driver_execute_inspect`, `opts_mul_usize` | `driver` | Core |
| `compiler/driver/stages/build.ax` | Driver pipeline split seam: object-model emission, attribute libs, low-memory per-module build & native link orchestration | `driver_emit_objmodel`, `driver_build_low_memory_per_module`, `driver_execute_build_into_ctx` | `driver` | Core |
| `compiler/driver/stages/frontend.ax` | Driver pipeline split seam: per-stage steps (`source`..`interp`), std on-demand loading, forbidden imports, inline-asm & spawn `Send` checks | `pipeline_stage_source`, `pipeline_run_stages`, `pipe_std_on_demand` | `driver` | Core |
| `compiler/driver/stages/inspect.ax` | Driver pipeline split seam: diagnostic flushing, WLIB diag patching, `--emit`/`inspect` output & OptIR file dump | `driver_flush_diagnostics`, `driver_execute_inspect_ctx`, `driver_emit_optir_file` | `driver` | Core |
| `compiler/driver/stages/objemit.ax` | Driver pipeline split seam: PE specialization, exports/DLL-import lowering, TLS statics, fixed overlays, `.axmeta` & std-ref visitor | `pipe_emit_axmeta_section`, `pipe_emit_statics`, `pipe_build_item_body` | `driver` | Core |
| `compiler/elf/` | Static Linux x86-64 ELF executables: image writer, `_start` and runtime stubs over the `compiler/link` link model (SPEC-80) | `elf_link_to_buf`, `elf_write_image` | `link` | Core |
| `compiler/fmt/` | CST trivia, Wadler-Lindig printer & formatter verification | `doc_engine_init`, `fmt_verify_stats_empty` | `driver` (tooling) | Core |
| `compiler/hir/` | High-level IR definitions and AST-to-HIR lowering | `lower_ast`, `hir_postprocess_items` | `hir` | Core |
| `compiler/incremental/` | Four-tier 128-bit fingerprinting & incremental action cache | `fp_stream_new`, `inc_cache_compute_action_digest` | `driver` (query/cache) | Core |
| `compiler/interp/` | Deterministic MIR interpreter & host-intrinsic oracle | `interp_tls_cleanup`, `mir_body_map_init` | `interp` | Core |
| `compiler/interp/exec/intrinsics.ax` | MIR interpreter split seam: core intrinsic evaluation, CPUID/XGETBV simulation & `catch_unwind`/panic intrinsics | `eval_core_intrinsic`, `interp_try_eval_arch_cpuid_xgetbv`, `interp_try_eval_panic_intrinsic` | `interp` | Core |
| `compiler/interp/exec/reflect.ax` | MIR interpreter compile-time reflection intrinsics (`@reflect_intrinsic`, SPEC-61) | `interp_reflect_call`, `interp_reflect_is_intrinsic` | `interp` | Core |
| `compiler/interp/exec/sched.ax` | MIR interpreter split seam: cooperative thread/task/fiber scheduler, concurrent pairs, futexes, AIO waiters & unwind routing | `interp_classify_thread_fn`, `exec_task_terminator`, `sched_run_main` | `interp` | Core |
| `compiler/interp/exec/simd.ax` | MIR interpreter split seam: lane-by-lane `Vector<T, N>` / `Mask<N>` SIMD evaluator (SPEC-42) | `exec_assign_simd` | `interp` | Core |
| `compiler/interp/exec/stmt.ax` | MIR interpreter split seam: assign/rvalue/atomic/builtin statement execution & dynamic capability locks | `exec_single_mir_stmt`, `exec_assign_binop`, `exec_atomic_stmt`, `exec_builtin_call` | `interp` | Core |
| `compiler/interp_opt/` | Session wiring for comptime eval, MIR opt, and MIR interpreter | `session_run_interp`, `session_opt_body` | `interp\|opt` (session) | Session |
| `compiler/kernel/` | Arenas, dynamic arrays, hashing, IDs, string interner | `arena_new`, `raw_dynarray_new`, `ax_hasher_new` | `kernel` | Core |
| `compiler/kernel_source_diag/` | `CompilerSession` definition & source/diagnostic session API | `session_new`, `session_init` | `kernel`/`source`/`diag` (session) | Session |
| `compiler/lex/` | UTF-8 scanner, token definitions, lexical flags | `lex_result_init`, `ax_utf8_decode` | `lex` | Core |
| `compiler/lexer/` | Session wiring for file/virtual-file lexing & token rendering | `session_lex_file`, `session_render_tokens_into` | `lex` (session) | Session |
| `compiler/link/` | PE32+ executable/DLL/import-lib linker, GC/ICF, runtime stubs | `linker_emit_runtime_stubs`, `linker_report_diag` | `link` | Core |
| `compiler/lir/` | Target-independent Low-level IR & MIR-to-LIR lowering | `lir_lower_opt`, `lir_lower_ext_opt` | `lir` | Core |
| `compiler/lsp/` | Language Server Protocol handlers, JSON-RPC types & VFS | `lsp_engine_new`, `gen_id_new` | `driver` (tooling) | Core |
| `compiler/mir/` | Mid-level IR, HIR/THIR-to-MIR builder, drop & async lowering | `mb_resolve_ty`, `async_local_used_from` | `mir` | Core |
| `compiler/mir/lower/calls.ax` | MIR builder split seam: intrinsic, SIMD, atomic, volatile, CT-barrier, arch, inline asm, `drop_in_place` & global allocator call lowering | `mb_try_build_intrinsic_call`, `mb_try_build_simd_call`, `mb_try_build_global_alloc_call` | `mir` | Core |
| `compiler/mir/lower/consts.ax` | MIR builder split seam: constant eval, zero-init, TLS/static/const-agg materialisation & fixed/overlay places | `mb_eval_const_int_expr`, `mb_build_static_local`, `mb_emit_zero_init_temp` | `mir` | Core |
| `compiler/mir/lower/control.ax` | MIR builder split seam: control flow (`if`/`while`/`loop`/`match`/`jump`/`try`), statements, blocks & closures | `mb_build_control_or_call_expr`, `mir_build_stmt`, `mir_build_block`, `mir_build_closure` | `mir` | Core |
| `compiler/mir/lower/drops.ax` | MIR builder split seam: scope cleanup, defers, drops, panic handlers & assert helpers | `mb_emit_scope_cleanup`, `mb_pop_scope`, `mb_emit_assert` | `mir` | Core |
| `compiler/mir/lower/mono.ax` | MIR builder split seam: monomorphization, trait default instantiation, multiversion & comptime call resolution | `mir_drain_mono_worklist`, `mir_comptime_resolve_call`, `mb_build_mv_dispatcher_body` | `mir` | Core |
| `compiler/mir/lower/patterns.ax` | MIR builder split seam: match lowering, pattern local declaration, guard places & or-patterns | `mb_build_pat_match`, `mb_pat_test_in_place`, `mb_pat_bind_in_place` | `mir` | Core |
| `compiler/mir/lower/places.ax` | MIR builder split seam: place projections, bounds/range checks, overlap/snapshot analysis & lvalue lowering | `mir_build_lvalue`, `mb_emit_index_bounds_check`, `mb_places_may_overlap` | `mir` | Core |
| `compiler/mir/lower/rvalues.ax` | MIR builder split seam: operand, rvalue, binary-expression & special-index lowering | `mb_build_operand`, `mb_build_binary_expr`, `mb_build_index_special_expr` | `mir` | Core |
| `compiler/obj/` | COFF object model & relocatable `.obj` writer | `coff_buf_new` | `obj` | Core |
| `compiler/obj_link_driver/` | Integration facade & `axiomc_main` CLI entry point | `axiomc_main` | `driver` (session) | Session |
| `compiler/opt/` | MIR passes & Optimizer 2.0 (`OptIR`, `MemorySSA`, SROA, loops, BCE, LTO/PGO) | `opt_cfg_compute_reachable`, `opt_cfg_fold_const_switches` | `opt` | Core |
| `compiler/own/` | Capability, move, initialization & unsafe checking on MIR | `own_region_relate`, `cap_resolve_root_local` | `own` | Core |
| `compiler/own_mir_verify/` | Session wiring for ownership, MIR lowering, drop, and verification | `MirBody`, `MirBuilder` re-exports & session pipeline | `own`/`mir`/`verify` (session) | Session |
| `compiler/parallel/` | Deterministic work-stealing scheduler & parallel CGU codegen | `parallel_codegen_init`, `snapshot_epoch_new` | `driver` (parallel) | Core |
| `compiler/parser/` | Session wiring for parsing and AST rendering | `session_parse_file`, `session_render_ast_into` | `syntax` (session) | Session |
| `compiler/pkg/` | SemVer, dependency resolver & package distribution | `semver2_zero`, `pkg_source_kind_prefix` | `driver` (pkg) | Core |
| `compiler/query/` | Demand-driven `CompilerDB`, cycle recovery & dependency tracking | `revision_id_new`, `engine_cycle_recovery_for_kind` | `driver` (query) | Core |
| `compiler/refactor/` | Semantic code actions, refactoring transforms & VCS diff/merge | `code_action_evaluate_context`, `axdiff_item_decl_new` | `driver` (tooling) | Core |
| `compiler/resolve/` | Name resolver, lexical ribs & symbol tables | `resolve_file_into`, `push_scope` | `resolve` | Core |
| `compiler/resolve_hir/` | Session wiring for name resolution, std prelude & HIR lowering | `session_resolve_ast_into`, `session_lower_hir` | `resolve`/`hir` (session) | Session |
| `compiler/sdk/` | Sysroot & external toolchain discovery | `sdk_diag_code_name`, `toolchain_diag_code_name` | `driver` (sdk) | Core |
| `compiler/source/` | `SourceDatabase`, virtual files, byte spans & line/col mapping | `source_db_init`, `Span.new` | `source` | Core |
| `compiler/syntax/` | AST node definitions and recursive-descent parser | `ax_parse`, `ast_alloc_zeroed` | `syntax` | Core |
| `compiler/target/` | Target-specific ISel, frame/regalloc & x86-64 machine encoder (`x64/`) | `x64_target_desc_win64`, `x64_reg_is_gpr` | `target/x64` | Core |
| `compiler/test_runner/` | Built-in test discovery, outcome classification & diffing | `test_outcome_is_passed` | `driver` (tooling) | Core |
| `compiler/traits/` | Trait solver and generic monomorphization | `mono_has_concrete_args`, `hir_item_name_sv` | `traits` | Core |
| `compiler/typeck/` | Session wiring for type checking & THIR rendering | `session_typeck_into`, `session_render_thir_into` | `types` (session) | Session |
| `compiler/typeck_traits/` | Session wiring for typeck, trait solving & monomorphization | `session_typeck_and_seed_mono` | `traits` (session) | Session |
| `compiler/types/` | Type interner, layout/size/align, exhaustiveness & type checker | `type_layout`, `match_check_exhaustiveness_with_tv` | `types` | Core |
| `compiler/types/check/calls.ax` | Typeck split seam: call & method resolution, SIMD intrinsics, generic/future/callable bounds & async/gen recursion | `check_call`, `check_expr_method_call`, `check_recursive_async_fns` | `types` | Core |
| `compiler/types/check/coercion.ax` | Typeck split seam: coercion, numeric promotion lattice & literal/arithmetic checks | `coerce`, `join_int`, `check_binary` | `types` | Core |
| `compiler/types/check/exprs.ax` | Typeck split seam: expression checking, closures, captures, place mutability, blocks & spawn verification | `check_expr`, `check_block`, `verify_closures_and_spawns` | `types` | Core |
| `compiler/types/check/items.ax` | Typeck split seam: item collection, signatures, path type lookup & item validation | `hir_type_to_typeid`, `lookup_path_type`, `typeck_pass1a`, `finalize_types` | `types` | Core |
| `compiler/types/check/patterns.ax` | Typeck split seam: pattern typing, irrefutability, bindings & pattern/loop desugaring | `check_pat`, `is_pat_irrefutable`, `desugar_for` | `types` | Core |
| `compiler/types/check/profiles.ax` | Typeck split seam: freestanding profiles, entry/naked/section/interrupt validation & runtime capability graph | `check_freestanding_attrs_and_interrupts`, `typeck_check_profile` | `types` | Core |
| `compiler/types/check/thir_emit.ax` | Typeck split seam: THIR S-expression emitter | `emit_thir` | `types` | Core |
| `compiler/types/check/unsafe_check.ax` | Typeck split seam: unsafe validation, safety profiles (`@forbid_unsafe`, ambient authority) & target-feature checks | `unsafe_check`, `typeck_check_safety_profile`, `typeck_check_target_features` | `types` | Core |
| `compiler/verify/` | Structural MIR verifier, pass contracts & translation validation | `verify_types_compatible`, `verify_check_place_projections` | `verify` | Core |

---

## 4. Looking Inside Each Stage

### CLI `inspect` & `--emit=<name>`

Verified against `axiomc2.exe inspect --help` and `compiler/driver/{opts.ax,pipeline.ax}`:

- **Listed by `axiomc inspect --help`**:
  - `tokens` — dump the lexer token stream
  - `ast` — dump the parsed AST
  - `resolved` — dump the resolved AST
  - `hir` — dump the lowered HIR
  - `thir` — dump the typed HIR
  - `mir` — emit MIR (parse from `.mir` or lower from `.ax`)
  - `lir` — emit LIR (parse from `.mir` or lower from `.ax`)
  - `mi` — dump the x64 machine IR
  - `mc` — dump final machine instructions and hex bytes
  - `obj` — emit COFF object file
- **Additional internal `--emit=` views handled in `compiler/driver/pipeline.ax`**:
  - `mir-opt` — post-optimization MIR
  - `optir` — Optimizer 2.0 SSA `OptIR`
  - `memssa` — `MemorySSA` view
  - `async-layout` — lowered `async fn` state-machine layout report

Top-level subcommands (`axiomc --help`): `build`, `check`, `--features`, `inspect`, `run`, `version`, `help`.

### Encoder Cross-Check, Build, and Test Tools

- **x86-64 Encoder Cross-Check**: [`../tools/gen_encode_tests.py`](../tools/gen_encode_tests.py) generates instruction vectors using GNU `as` + `objdump` into [`../tests/encode/encode_tests.inc`](../tests/encode/encode_tests.inc), cross-checking `compiler/target/x64/encode.ax` byte-for-byte.
- **Self-Hosted Build Chain**: [`../tools/build_axiomc.py`](../tools/build_axiomc.py) builds `bootstrap/axiom0` (C11) if needed, strips external C compilers/linkers from `PATH`, compiles Stage-1 (`axiomc1.exe`) with `axiom0`, and compiles Stage-2 (`axiomc2.exe`) with `axiomc1` (use `--stage 3` to verify Stage-2 == Stage-3 `FIXED-POINT` determinism).
- **Test Runner**: [`../tools/axtest.py`](../tools/axtest.py) discovers and runs all test suites (`--list`, `-j 2`, `--exclude-requires axiom0-internal`, `--no-cache`).
- **Architecture & Spec Links**: [`../tools/archcheck.py`](../tools/archcheck.py) enforces acyclic module layering; per-stage design specifications are indexed in [`../spec/INDEX.md`](../spec/INDEX.md).

---

## 5. Memory Lifetimes (ADR-0064 D3)

Every arena and phase table in `PipelineCtx` (`compiler/driver/pipeline.ax`) belongs to a single phase and is released at its last consumer on the default `build`/`check`/`run` paths. Setting `AXIOM_DEBUG_POISON_ARENA=1` fills every released arena chunk with `0xDD` (`BACKEND_ARENA_POISON_BYTE`) before freeing/resetting so any dangling pointer fails deterministically.

### Arena & Structure Lifetime Table

| Structure | Backing Arena / Storage | Producer(s) | Last Consumer | Released When (`build`/`check`/`run`) | Pointers Into It From Later Phases / Escape Audit |
|---|---|---|---|---|---|
| `PipeTokCache` (`tc` in `pipeline_stage_source`) | Local `tc.arena` (`Arena`) | `pipeline_stage_source` (`pipe_tc_get`) | `pipe_std_on_demand` (end of `STAGE_SOURCE`) | End of `STAGE_SOURCE` (`pipe_tc_free`, poisoned when `debug_poison_arenas`) | None; `PipeCodeTok` slices point into `proj.arena` source text, never outlive `STAGE_SOURCE`. |
| Non-main file `LexResult` (`f_lex` in `pipeline_stage_parse`) | Local `f_lex.arena` + heap `tokens`/`comments` | `session_lex_file` | `session_parse_tokens` (same loop iteration) | Immediately after parsing each file (`ax_lex_result_free`, poisoned when `debug_poison_arenas`) | `clone_lex_strings_to_arena` copies all string/float literal bytes into `parse_arena` before `f_lex` is freed. |
| Main file `ctx.lex_res` (`LexResult`) | `ctx.lex_res.arena` + heap `tokens`/`comments` | `pipeline_stage_lex` | `pipeline_stage_parse` (or `inspect --emit=tokens` at `STAGE_LEX`) | End of `STAGE_PARSE` (`pipe_release_lex_result`, skipped if `keep_frontend_arenas`) | `clone_lex_strings_to_arena` copies all token literal bytes into `parse_arena`; `EMIT_TOKENS` stops at `STAGE_LEX` and sets `keep_frontend_arenas = true`. |
| Resolver tables (`Scope`, `LabelScope`, `Module`, `Symbol`, `VisitedImport`) | `ctx.resolve_arena` | `pipeline_stage_resolve` (`session_resolve_ast_into`) | End of `STAGE_RESOLVE` | End of `STAGE_RESOLVE` (`pipe_poison_and_destroy_arena`, skipped if `keep_frontend_arenas`) | None; `record_symbol_naming` duplicates `module_paths`/`canonical_names` onto the heap in `rmap.naming_ctx`; diagnostics allocate messages in `sess.diag_sink.arena`. |
| `ctx.ast` (`Ast` nodes, `AstDottedName.segments`, cloned literal bytes) | `ctx.parse_arena` | `pipeline_stage_parse` (`session_parse_tokens`, `clone_lex_strings_to_arena`, `session_ensure_module_header`) | `pipeline_stage_hir` (`session_lower_hir`; or `inspect --emit=ast/resolved/hir`) | End of `STAGE_HIR` (`pipe_release_parse_and_resolve_maps`: poisons/destroys `parse_arena`, zeroes `ctx.ast.items`; skipped if `keep_frontend_arenas`) | None after T783: `hir_clone_token` deep-copies `Token.str_ptr` and `hir_clone_dotted` deep-copies `AstDottedName.segments` into `hir_arena`; `Span` is a value struct into `sess.source_db`; `StrId` indexes `sess.interner`; parser diagnostics live in `sess.diag_sink.arena`; `interp.ax` fallback loop guards on `(*ctx.ast).items != 0`. |
| `ctx.rmap` AST node maps (`node_map`, `module_access_nodes`, `extern_nodes`) | Heap-allocated `NodeMap` hash tables | `pipeline_stage_resolve` | `pipeline_stage_hir` (`session_lower_hir`; or `inspect --emit=resolved`) | End of `STAGE_HIR` (`resolve_map_release_node_maps`, skipped if `keep_frontend_arenas`) | None; keys are `Ast*` addresses destroyed with `parse_arena`. `rmap.next_symbol_v` (scalar) and `rmap.naming_ctx` remain alive. |
| `ctx.rmap.naming_ctx` (`NamingCtx`: `module_paths`, `canonical_names`) | Heap-owned `NamingCtx` + duplicated `StrView` buffers | `pipeline_stage_resolve` (`record_symbol_naming`) | `pipe_format_demangled_sym` during `build.lir_encode` (`driver_emit_objmodel_filtered_ex`) | `pipeline_ctx_free` (`resolve_map_free`) | `HirPath.def_mod`/`def_name` are copied into `hir_arena` during HIR lowering; backend demangler reads `naming_ctx` directly and copies into `backend_arena`. |
| `ctx.hir` + `ctx.mono` (`HirFile`, `MonoEngine` clones) | `ctx.hir_arena` | `pipeline_stage_hir`, `pipeline_stage_typeck` (mono seeding), `hir_postprocess_items` | `driver_execute_build_into_ctx` (`pipe_collect_attr_libs`, `pipe_find_entry_cname`) / `STAGE_INTERP` | `pipeline_ctx_free` (`arena_destroy`) | Referenced by `MirBuilder`, `backend_emit_const_tables_ex`, `driver_emit_objmodel_filtered_ex`, `pipe_collect_attr_libs`, `pipe_find_entry_cname`, and `thir` item/expr pointer keys. |
| Typeck transient state (`TypeckCtx`: `lits`, `negs`, `vars`, `loops`, `const_eval_stack`) | Local heap arrays inside `typeck_file` | `pipeline_stage_typeck` | End of `typeck_file` | End of `typeck_file` (`heap_free`) | None; results are written into `ctx.thir` and `sess.diag_sink`. |
| `ctx.thir` expression/pattern/param maps (`expr_types`, `pat_types`, `expr_variants`, `pat_variants`, `expr_methods`, `param_types`, `expr_substs`, `pat_substs`, `expr_try_info`, `tf_allowed_spans`) | Heap-allocated hash tables + span array in `Thir` | `pipeline_stage_typeck`, `session_comptime_check_and_eval` | `build.collect` (`mir_build_fn` / `driver_emit_objmodel_filtered_ex`) or `STAGE_OWN` / `STAGE_INTERP` | End of `build.collect` when `filter_fid_v == 0 && !keep_frontend_arenas` (`thir_release_expr_tables`); else `pipeline_ctx_free` (`thir_free`) | None after `build.collect`; `build.consts` / `build.lir_encode` / `build.obj_final` only read `interner`, `orig_item_names`, `item_types`, `symbol_types`, `symbol_consts`, `item_target_features`, `session_target_features`. Multi-file `filter_fid_v != 0` loops keep them until `pipeline_ctx_free`. |
| `ctx.thir.interner` + item/symbol tables (`orig_item_names`, `item_types`, `symbol_types`, `symbol_consts`, `item_target_features`) | `ctx.thir.interner.arena` + heap maps | `pipeline_stage_typeck`, `session_comptime_check_and_eval`, `mir_build_fn`, backend type interning | `build.lir_encode` / `build.obj_final` (`lir_lower_ext_opt`, `backend_emit_const_tables_ex`, `pipe_format_demangled_sym`, `pipe_emit_axmeta_section`) | `pipeline_ctx_free` (`thir_free`) | `TypeId`s are `u32` handles into `thir.interner`; constant aggregates in `symbol_consts` point into `thir.interner.arena`; `orig_item_names` preserves unmangled names for disambiguated bare `@export` impl methods (T792). |
| `ctx.mir_arena` (`MirBody`s) | `ctx.mir_arena` | `pipeline_stage_own`, `build.collect` (`mir_build_fn`, `session_drop_elaborate_body`, `session_opt_body`) | `build.lir_encode` (per-function lowering) / `STAGE_INTERP` | `pipeline_ctx_free` (per-body release planned in T784) | `bodies_buf` in `driver_emit_objmodel_filtered_ex` holds `*mut MirBody` pointers into `mir_arena`. |
| `ctx.backend_fn_arena` (LIR, ABI, x64 MI, frame/regalloc, per-fn string/fixup temps) | `ctx.backend_fn_arena` | `driver_emit_objmodel_filtered_ex` per-function loop | End of each function's encode into `ObjModel` | Reset after each function (`backend_fn_arena_reset`, poisoned when `debug_poison_arenas`); destroyed after loop | None; `ObjModel` owns copies of emitted section bytes, relocations (`SymbolId`), and symbol/section names (T782). |
| `ctx.backend_arena` (persistent backend tables, `ctable`, linker arg buffers) | `ctx.backend_arena` | `driver_emit_objmodel_filtered_ex`, `driver_execute_build_into_ctx` | End of PE/COFF/archive link and write | `pipeline_ctx_free` (`arena_destroy`) | Holds `ctable`, `items_buf`/`bodies_buf`, `attr_ptrs`, `entry_cname`, and `out_path` through link/write. |
| `ctx.sess` (`sess.arena`, `sess.interner`, `sess.source_db`, `sess.diag_sink`) | `CompilerSession` arenas + heap tables | All stages (source loading, interning, diagnostics) | `driver_flush_diagnostics` + `pipe_write_dep_file` (end of command) | `pipeline_ctx_free` (`session_free`) | Session-wide storage: every `StrId`, `Span`, and `Diagnostic` depends on `sess`. |
| `ctx.proj` (`Project` manifest, file list, source texts) | `ctx.proj.arena` + heap `files` | `pipeline_stage_source` | `pipe_write_dep_file` (end of command) | `pipeline_ctx_free` (`project_free`) | `ProjectFile.text` and `manifest` strings live in `proj.arena` until teardown. |
| Comptime cache (`CtmCache`, `compiler/driver/ctm_cache.ax`) | Caller-supplied `Arena` (`ctm_cache_new`) | Standalone comptime cache / tests (not embedded in `PipelineCtx`) | Caller's cache lifecycle | Caller destroys its arena (64 MB LRU cap planned in T784) | Decoded `ConstValue` strings/aggregates are copied into the caller's `arena` by `ctm_decode_const_value`. |
| Reflection (`@reflect` / type reflection) | `ctx.hir_arena` / `ctx.thir.interner.arena` | `pipeline_stage_typeck` (typeck reflection queries) | `pipeline_stage_typeck` / `build.collect` | Same as `hir_arena` / `thir.interner` | Reads HIR and `thir.interner` only; never holds pointers into `parse_arena` or `resolve_arena`. |
| Tooling entry points (`inspect`, `fmt`, `lsp`, `doc`, `refactor`, `query`) | `inspect` uses `PipelineCtx` with `keep_frontend_arenas = true`; `fmt`/`lsp`/`doc`/`refactor`/`query` use their own standalone engines/arenas (do not share `PipelineCtx`) | Respective subcommand entry points | Subcommand completion | `inspect`: `pipeline_ctx_free`; `fmt`/`lsp`/etc.: engine teardown | `PipelineCtx.keep_frontend_arenas` defaults to `false` and is explicitly enabled only by `driver_execute_inspect_ctx`. |
