# T799w — Self-build at `-O1` needs at most 900 MB — report round 1

## Outcome

One-line fix applied in the main tree after the architect unblock extended `paths:` with
`compiler/interp` and `compiler/interp_opt`: `interp_ctx_dealloc`
(`compiler/interp/value.ax`) now destroys the evaluation arena before freeing the
`InterpCtx` struct. `compiler/interp_opt/session.ax` needed no change. No cap and no
baseline number was raised.

```diff
 pub fn interp_ctx_dealloc(ctx_ptr: *mut InterpCtx) {
     if (ctx_ptr as usize) != 0 {
         unsafe {
+            arena_destroy(mut_view((*ctx_ptr).arena));
             heap_free(ctx_ptr as *mut u8, size_of<InterpCtx>(), align_of<InterpCtx>());
         }
     }
 }
```

## Root cause (measured round 0, HEAD 19c06949)

Every item-level `const`/`static` evaluation creates an `InterpCtx`
(`session_eval_const_expr_into`, `compiler/interp_opt/session.ax`), whose `arena`
(`interp_ctx_init`, `compiler/interp/value.ax`) holds the MIR bodies of every callee
built on demand for that evaluation. Cleanup called `interp_ctx_free_allocs`,
`interp_host_cleanup`, then `interp_ctx_dealloc` — which freed only the `InterpCtx`
struct and **never destroyed `ctx.arena`**. The arena leaked once per evaluated item;
comptime evaluation retained 198.9 MB after it returned, growing with the number/size
of const items and their transitive callees, which is why the peak crossed the cap as
T559/T066/T588 landed. At HEAD the Linux resident peak was 876.1 MB (memgate b5 PASS on
Linux), but the deterministic `heap_peak` was 1,068.8 MB, which the Windows
private-commit peak (1035.5 MB in the task) tracks.

## Measurement round 1 (Linux x86-64, this VM, snapshot `build-snap-T799w`)

Self-build `--stage 3 --force --seed build/axiomc2` (seed = pre-fix compiler):

| stage | wall | peak_ws (Linux resident) |
|---|---|---|
| SEED-A (O1, pre-fix seed compiles patched sources) | 81.85 s | 877.1 MB |
| STAGE2 (O1) | 74.10 s | 865.8 MB |
| STAGE3 (O1) | 73.68 s | 865.9 MB |

`FIXED-POINT (O1) OK`, sha256 `9ed8269c…`, 7,941,368 bytes.

Same bundle input (`build-T799w/dir_stage2_O1/axiomc_bundle.ax`, `-O1 --mem-report`),
pre-fix compiler vs patched compiler:

| metric | before | after |
|---|---|---|
| `heap_live` at typeck end | 724.2 MB | 525.6 MB |
| `heap_peak` (build.collect) | 1,068,753,939 B (1068.8 MB) | **870,082,899 B (870.1 MB)** |
| `ws_peak` (Linux resident) | 877.6 MB | 865.8 MB |
| wall | 77.0 s | 74.4 s (one run each, within noise; no CPU regression) |
| output sha256 | `d98b4a36…` | `d98b4a36…` (byte-identical, `cmp` clean) |

Projected Windows commit peak: 1035.5 − ~199 ≈ **837 MB**, below the 900 MB acceptance
and the 970 MB early-warning level. This projection must be confirmed by the Windows CI
job / a Windows memgate run after push; Linux resident pages understate it because most
leaked arena pages were never touched again.

## Safety: computed `const Str`

The round-0 concern was a `CONST_STR` whose `str_bytes` points into the evaluation
arena (`interp_resolve_synth_ptr` in `compiler/interp_opt/session.ax`). A `Str` result
of a `comptime fn` can only view literal/static data — returning a view of a locally
built `String` is a comptime escape (`AX_CTM_RESOURCE_ESCAPE`, covered by
`tests/ui/comptime/qa_t575_escape_adversarial_err.ax`) — so no `str_bytes` can point
into `ctx.arena`. Verified directly with the patched compiler: a program with
`const GREETING: Str = pick(6u32)` (comptime fn computing a branch over a loop, then
returning a literal), eight further const evaluations churning the allocator, and a
second `pick(6u32)` const printed both strings correctly and exited 0, identical to the
pre-fix compiler. The same session also showed failing comptime diagnostics
(`AX_CONST_OVERFLOW`) still render fully before dealloc. `tests/run/comptime` is outside
this task's `paths:`, so no test file was added there; QA should add this case as a
run test (program reproduced in the QA brief) if it wants it pinned.

Other `interp_ctx_dealloc` callers (oracle `run`, session helpers in
`compiler/interp/interp.ax` and `compiler/interp_opt/session.ax`) free the context at
the end of a run, after diagnostics are rendered; destroying the arena there only
releases memory that previously leaked for the process lifetime.

## Verification (impl stage, snapshot, patched compiler)

- Targeted `axtest.py run/comptime ui/comptime mir/comptime -j 2
  --exclude-requires axiom0-internal`: TOTAL 137, PASS 135, FAIL 0, SKIP 2.
- Smoke: TOTAL 59, PASS 54, FAIL 0, SKIP 5 (windows-only).
- `tools/archcheck.py`: 296 files, 0 violations. `harness_check.py`: HARNESS OK.
- Full taskgate is the QA stage's job.

## Acceptance items not measurable on this Linux VM

- `b5_axiom0_stage1` (3700.7 MB vs 3634 MB limit): no axiom0 on Linux; the fix does not
  touch stage 1, and its number needs the Windows re-recorded stub list. The leak fix
  reduces every later stage that evaluates const items, but stage 1 itself is the
  axiom0-built compiler, so this item still needs a Windows measurement after push.
- No-seed self-build peak (1042.7 MB in the task): the axiomc1 chain is Windows-only
  here; the seeded stages above are the same code path and dropped by the same ~199 MB
  of heap, projecting ≈844 MB, below the 1024 MB cap.
- Windows `b5_selfbuild_O1` ≤ 900 MB: projected ≈837 MB, to confirm on Windows CI.

## Files changed
- compiler/interp/value.ax
- _workspaces/reports/T799w-report.md

STATUS: COMPLETE round=1
