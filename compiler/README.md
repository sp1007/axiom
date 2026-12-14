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

## 3. Module Map (All 44 Directories under `compiler/`)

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
| `compiler/fmt/` | CST trivia, Wadler-Lindig printer & formatter verification | `doc_engine_init`, `fmt_verify_stats_empty` | `driver` (tooling) | Core |
| `compiler/hir/` | High-level IR definitions and AST-to-HIR lowering | `lower_ast`, `hir_postprocess_items` | `hir` | Core |
| `compiler/incremental/` | Four-tier 128-bit fingerprinting & incremental action cache | `fp_stream_new`, `inc_cache_compute_action_digest` | `driver` (query/cache) | Core |
| `compiler/interp/` | Deterministic MIR interpreter & host-intrinsic oracle | `interp_tls_cleanup`, `mir_body_map_init` | `interp` | Core |
| `compiler/interp_opt/` | Session wiring for comptime eval, MIR opt, and MIR interpreter | `session_run_interp`, `session_opt_body` | `interp\|opt` (session) | Session |
| `compiler/kernel/` | Arenas, dynamic arrays, hashing, IDs, string interner | `arena_new`, `raw_dynarray_new`, `ax_hasher_new` | `kernel` | Core |
| `compiler/kernel_source_diag/` | `CompilerSession` definition & source/diagnostic session API | `session_new`, `session_init` | `kernel`/`source`/`diag` (session) | Session |
| `compiler/lex/` | UTF-8 scanner, token definitions, lexical flags | `lex_result_init`, `ax_utf8_decode` | `lex` | Core |
| `compiler/lexer/` | Session wiring for file/virtual-file lexing & token rendering | `session_lex_file`, `session_render_tokens_into` | `lex` (session) | Session |
| `compiler/link/` | PE32+ executable/DLL/import-lib linker, GC/ICF, runtime stubs | `linker_emit_runtime_stubs`, `linker_report_diag` | `link` | Core |
| `compiler/lir/` | Target-independent Low-level IR & MIR-to-LIR lowering | `lir_lower_opt`, `lir_lower_ext_opt` | `lir` | Core |
| `compiler/lsp/` | Language Server Protocol handlers, JSON-RPC types & VFS | `lsp_engine_new`, `gen_id_new` | `driver` (tooling) | Core |
| `compiler/mir/` | Mid-level IR, HIR/THIR-to-MIR builder, drop & async lowering | `mb_resolve_ty`, `async_local_used_from` | `mir` | Core |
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
