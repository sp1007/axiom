# T651o QA Report

## Round 0

- **Task**: `T651o` — E16.9 — Every function a program uses is emitted: std calls in any module, functions in tables, generic instances in libraries
- **Snapshot**: `build-snap-T651o/` (HEAD `a53555d` + T651o's 5 changed files, bundles regenerated)
- **Compiler under test**: `build-snap-T651o/build/axiomc2.exe` (`11237376` bytes)
- **HEAD comparison binary**: `_workspaces/artifacts/compiler-cache/axiomc2_O1_db9708fb46cb8d06.exe` (`11227136` bytes)

### Checks performed

1. **`taskctl.py changes T651o` (from repo root)** — exit 0, no `REFUSED` lines:
   - `_workspaces/reports/T651o-report.md`
   - `compiler/backend/session.ax`
   - `compiler/driver/pipeline.ax`
   - `compiler/link/import.ax`
   - `tests/build/std_reach/check_std_reach.py`
   - `tests/build/std_reach/std_reach.test`

2. **`harness_check.py`** — exit 0 (`HARNESS OK`; optional PreToolUse guard hook warning only).

3. **Full `taskgate.py` in `build-snap-T651o/`**:
   ```
   python tools/taskgate.py --task T651o --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "d:/projects/compiler/new lang/_workspaces/artifacts/compiler-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T651o.json
   ```
   - Planned: 450 ids (own 1, affected 421, smoke 38; deduplicated), 12 under `selfhost/`; 2 deferred (`selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`)
   - `axtest: TOTAL 766 PASS 750 FAIL 1 SKIP 15 XFAIL 0` (16m10s)
   - `build/std_reach/std_reach.test`: `PASS` (21.5s)
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK`
   - `memgate: PASS (exit 0, 8.0 s, milestone M2)` — all 5 workloads PASS (`b1_hello_O0`, `b1_hello_O1`, `b2_json_fmt_O1`, `b3_intrinsic_ops_O1`, `b4_gen_large_O1`)
   - `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`
   - Cache: `CACHED 0, miss 232, uncacheable 218, stored 195, dep_source exact, mismatch none`
   - Single failure: `link/freestanding/freestanding_image.test` — **independently verified pre-existing at HEAD** (see item 5).

4. **Direct `check_std_reach.py` run (confirming WSL Linux execution)**:
   ```
   python build-snap-T651o/tests/build/std_reach/check_std_reach.py build-snap-T651o/build/axiomc2.exe <scratch>/std_reach_qa
   ```
   - Output: `std_reach checks passed (with WSL)` (exit 0, 30s).
   - Verified every row of the task table: multi-module std calls before (`b.ax`) and after (`z.ax`) `main.ax`, `[f; n]`, array literal, `static`, `const`, struct field, enum payload, passed as argument, returned (all in default, `--low-memory`, and `--target x86_64-linux` via WSL); private generic `fn h<T>` with differing signatures across modules (package build default/`--low-memory`/Linux + separate `--kind obj`) and equal signature with different bodies (separate `--kind obj`); `--kind lib` with generic + `std.io.println` + `std.path.is_separator` linked into an executable that runs.

5. **Pre-existing failure verification at HEAD**:
   ```
   python tools/axtest.py link/freestanding/freestanding_image.test --compiler "d:/projects/compiler/new lang/_workspaces/artifacts/compiler-cache/axiomc2_O1_db9708fb46cb8d06.exe" --build-dir build --no-cache -j 1
   ```
   - Result: `FAIL link/freestanding/freestanding_image.test: exit code 1, expected 0` — identical failure on pre-T651o HEAD binary. Not introduced by T651o.

6. **Shared MIR operand visitor audit (`compiler/driver/pipeline.ax` vs `compiler/mir/mir.ax`)**:
   - `MIR_STMT_*` (0..5): `ASSIGN`, `STORAGE_LIVE`, `STORAGE_DEAD`, `DROP`, `ATOMIC`, `INLINE_ASM` — all 6 covered.
   - `MIR_RVALUE_*` (0..15): `USE`, `REPEAT` (including `repeat_count_op`), `REF`, `LEN`, `CAST`, `OVERFLOWS_BINARY_OP`, `BINARY_OP`, `UNARY_OP`, `DISCRIMINANT`, `AGGREGATE`, and SIMD `VECTOR_OP..REDUCE` (10..15 via `mir_rvalue_is_simd`) — all 16 covered.
   - `MIR_TERM_*` (0..7): `GOTO`, `SWITCH_INT`, `RETURN`, `UNREACHABLE`, `DROP`, `CALL`, `ASSERT`, `SUSPEND` — all 8 covered.
   - Unknown kinds set `v.unknown_kind = true; v.bad_kind = ...;`, triggering `backend_report_ice` in `pipe_mark_body_std_refs_ex`.
   - Replaces `pipe_bodies_ref_sym`, `pipe_mark_body_static_refs`, and `pipe_mark_body_std_refs`; used across default build, `--low-memory` streaming path, and `use_multi_mod_objs` (`include_std_weak = true`).

7. **Adversarial check — undefined Axiom symbols containing `$` (`is_plausible_dll_import_sym`)**:
   Linked real COFF `.obj` files (compiled via `gcc -c`) containing undefined relocations to mangled Axiom symbols against both HEAD and T651o:
   - `a.b$c_I1E`: HEAD `rc=0` (bogus DLL import, exe created) -> T651o `rc=1`, `AX_LINK_UNDEFINED_SYMBOL`, no exe.
   - `__ax_missing$foo`: HEAD `rc=0` -> T651o `rc=1`, `AX_LINK_UNDEFINED_SYMBOL`, no exe.
   - `foo$bar$baz`: HEAD `rc=0` -> T651o `rc=1`, `AX_LINK_UNDEFINED_SYMBOL`, no exe.
   - `mod$fn_I123E`: HEAD `rc=0` -> T651o `rc=1`, `AX_LINK_UNDEFINED_SYMBOL`, no exe.
   - `mod$fn_I_123_E`: HEAD `rc=0` -> T651o `rc=1`, `AX_LINK_UNDEFINED_SYMBOL`, no exe.
   - `foo$`: HEAD `rc=0` -> T651o `rc=1`, `AX_LINK_UNDEFINED_SYMBOL`, no exe.
   - Positive control `KERNEL32.dll$GetCurrentProcessId`: T651o `build=0`, `run_exit=7`.

8. **Smoke binary sizes (HEAD vs T651o, independently measured)**:
   | Program | Mode | HEAD | T651o | Delta |
   |---|---|---:|---:|---:|
   | `s_exit.ax` | `-O0` | 2048 B | 2048 B | +0 B |
   | `s_exit.ax` | `-O1` | 2048 B | 2048 B | +0 B |
   | `s_println.ax` | `-O0` | 26112 B | 26112 B | +0 B |
   | `s_println.ax` | `-O1` | 12288 B | 12288 B | +0 B |
   | `s_unicode.ax` | `-O0` | 26112 B | 26112 B | +0 B |
   | `s_unicode.ax` | `-O1` | 12288 B | 12288 B | +0 B |

### Findings
None blocking.

### Follow-ups (non-blocking)
- `pipe_bodies_ref_sym`, `pipe_mark_body_static_refs`, and `pipe_mark_body_std_refs` do not receive `sess`, so only `pipe_mark_body_std_refs_ex` emits `AX_ICE_INTERNAL` directly on `v.unknown_kind`. Since every reachable body passes through `pipe_mark_body_std_refs_ex`, unknown kinds are caught, but passing `sess` or asserting inside the other wrappers would tighten coverage.
- Consider adding the undefined-`$`-symbol COFF check to `tests/build/std_reach/check_std_reach.py` in a future test-hygiene pass.
- Pre-existing failure `link/freestanding/freestanding_image.test` fails identically at HEAD (`axiomc2_O1_db9708fb46cb8d06.exe`).

## Files changed
(none)

VERDICT: PASS round=0
