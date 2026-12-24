# T799 — where the compiler spends its time

## Tóm tắt
Một lần tự biên dịch (`-O1`, bundle 10 MB) tốn khoảng 700 giây CPU; 577 giây trong đó là do một hàm trong bước kiểm tra kiểu duyệt lại
toàn bộ danh sách khai báo cho mỗi biểu thức. Hai bản vá thử nghiệm đưa tổng thời gian xuống còn 111 giây, file sinh ra giống hệt từng byte.
Bản vá chưa được đưa vào `compiler/`; danh sách việc nên làm ở mục 5 và 6. Chương trình có nhiều `impl` còn một chỗ chậm khác, chưa có bản vá.

## 1. How it was measured
- Compiler `base` = the compiler of T558k's gate (`08b5e34e` plus T558k, now commit `b95565ff`). `fix1`, `fix2` = the same sources plus the patches of section 3 (`fix2` includes `fix1`).
- Input: the compiler bundle, 10 MB, `-O1` unless stated, `--stack-reserve 67108864`, std of HEAD.
- Machine: 4 cores / 8 threads, 16 GB. **Other agents compiled and tested all the time** (T651e's gate and a self-build), so CPU time is given; wall is a little higher.
- "Runs" is the number of repeats. The full bundle was run once per compiler with `base` per input (12 minutes each); single runs are marked. Treat differences below 15 % between single runs as noise:
  the spread of five runs of the programs of section 4 was 4 to 22 %. Three runs of `base` over the bundle (the bundle to an object, and two versions with fix1 applied to an executable) took 691.6, 692.5 and 701.8 s, a spread of 1.5 %;
  two runs of `fix1` (input with fix1, and with fix1 and fix2) 161.4 and 166.4 s, 3 %. `fix2` was run once at `-O1` with timing.
- **Not measured**, because the machine ran out of memory and the coordinator then reserved it for T799e: the bundle at `-O0` (time and byte identity) and a repeat of `fix2`.
  The commands are in section 9.
- **Compiler built at `-O2` as the build tool: nothing to gain, it is the same program.** `c2.exe` (built at `-O1`) and `c2_O2.exe` (same source, built at `-O2`) are byte-identical, sha256 `60eeea92ef4374fc...` (found by QA, checked again).
  Reason: the driver has no `-O2` of its own; `-O2` sets the same flag as `-O1` (`dopts.opt_O1 = true`, compiler/driver/opts.ax:2447-2456), so the optimiser gets the same request.
- **All bundle times in this file were taken with the sampler attached** (it stops the compiler every 20 ms, 10 ms for the `--emit=obj` run). All compilers were measured the same way, so the comparison holds, but the absolute times include that cost, which I
  did not measure. The times of section 4 were taken without the sampler.
- Function shares come from a sampling profiler (5 to 20 ms, frame-pointer chain); names from the `--emit=obj` symbols. A share counts the samples in which the function is anywhere on the stack. Windows are given as CPU seconds of the run: deep
  recursion cuts the recorded stack, so "samples below `typeck`" would miss some.

## 2. Stages of the self-build, `-O1` (seconds, compiler's own timers, single runs)
| stage | base | fix1 | fix2 |
|---|---|---|---|
| source | 5.6 | 4.3 | 5.3 |
| lex | 2.7 | 2.7 | 3.0 |
| parse | 4.7 | 3.6 | 3.2 |
| resolve | 1.3 | 0.8 | 0.9 |
| hir | 2.3 | 1.8 | 1.8 |
| **typeck** | **577.5** | 27.0 | 12.5 |
| own | 52.5 | 43.2 | 33.3 |
| build | 73.9 | 81.0 | 53.3 |
| sum of stages | 720.5 | 164.3 | 113.3 |
| wall of the process | 720.8 | 164.5 | 113.4 |
| **CPU of the process** | **701.8** | **161.4** | **111.1** |

The stages cover more than 99 % of the wall time. All three compilers produce the same executable (sha256 `b786e4291c355efd...`).

Inside `build` (an `--emit=obj` run of `base`, 93 s): mir_opt 30.6 (`pipe_pe_try_call` has 22 % of CPU seconds 560 to 700 of this run), lir 14.3, mir_drop 11.4, frame and register allocation 9.2,
mir_build 8.8, obj_final 8.4, isel 4.8, encode 2.2, abi 1.1. Inside `own`: mir_build 12.0, own_rest 12.7, verify_own 10.8, mir_drop 3.0.

History: `tests/perf/selfhost.csv` (T086) recorded typeck 5.8 s and 126.6 s in total. T517 (4579f0ec, 2026-11-23) added the slow lookup and no test noticed: `build` and `own` have growth tests, `typeck` has none.

Peak memory of a self-build: about 914 MB working set (T559a's build log, same code size). I did not measure it with the patches.

## 3. Causes
"Items" are the top-level declarations. Except for 7 and 8, every one of these walks the whole item list for each use, so the cost grows with the square of the program.

| # | place | cost in `base` | evidence |
|---|---|---|---|
| 1 | `sec_find_mut_static_by_path`, compiler/types/check/unsafe_check.ax:1094: once per path expression | about 550 s (typeck with and without fix1) | 90.6 % of CPU seconds 15 to 570 of the `--emit=obj` run (nearly all of it typeck), 72.5 % of that whole run; 75.7 and 75.9 % of the two whole runs to an executable; **fix1 measured** |
| 2 | `pipe_pe_try_call`, compiler/driver/pipeline.ax:6329: once per call | about 25 to 29 s | profile; in fix2 |
| 3 | `check_intrinsic_hir`, compiler/types/check/items.ax:1228: clone lookup for every function | 8 to 12 s | profile; in fix2 |
| 4 | `pipe_check_spawn_send`, pipeline.ax:5032: `pipe_is_impl_fn_clone` per function | 9 to 10 s | profile; in fix2 |
| 5 | `find_fn_item_by_sym`, compiler/typeck_traits/session.ax:67 | about 6 s | profile; in fix2 |
| 6 | `lb_fn_item_target_features`, compiler/lir/builder.ax:4683: once per compiled function | about 7 s | fix2 on the bundle: 13.1 % of CPU seconds 60 to 111 (`build`), 6.0 % of the whole run; not fixed |
| 7 | `drop_zero_u8` in `drop_get_needs_cache`, compiler/mir/drop.ax:509: clears the whole cache, byte by byte, whenever `expr_methods` has grown | about 7 s | fix2 on the bundle: 12.0 % of seconds 27 to 60 (mostly `own`), 6.3 % of 60 to 111, 6.5 % of the whole run; not fixed |
| 8 | `verify_mir_own`, compiler/verify/verifier.ax: state per block and local copied and merged byte by byte | about 20 s inclusive, about two thirds of it in the byte loops | fix2 on the bundle: 33.5 % of seconds 27 to 60, 18.5 % of 60 to 111, 18.4 % of the whole run; not fixed |
| 9 | `pre_find_method_types`, compiler/types/check/patterns.ax:706, and `find_method_in_scope`, compiler/traits/solver.ax:1446: **every method call** resolves the self type of every `impl` and then walks all of them | small in the bundle, which has 26 `impl`s; about 12.7 of 25.4 s for a program with 1600 `impl`s | fix2 on the 4x program of section 4: 27.7 % and 22.4 % of the whole run (one or the other: 50.1 %), 40.9 % and 33.1 % of the part up to the end of typeck (17.1 s); not fixed |
| 10 | `conc_find_static_item`, compiler/own/unsafe.ax:1357: walks all items for a path in the unsafe check, unless the program has no static at all | nothing in the bundle (below 0.1 %); up to about 0.2 s of a `json_fmt` compile | **weak**, two short runs of `base` on `json_fmt`: 15.9 % of 145 samples (QA), 8.4 % of 997 samples (mine; half of those are outside the compiler's code); not fixed, goes to T799i |

Cause 9 matters to users more than to us: the self-build cannot show it.

## 4. Growth and the remaining cost
Synthetic program (functions, structs, two `impl`s per struct, generic calls), 1x = 200 units, five runs, minimum. The exponent is 1.0 for linear and 2.0 for quadratic.

| | cpu 1x | 2x | 4x | exponent 2x to 4x | typeck 4x | typeck exponent |
|---|---|---|---|---|---|---|
| base | 2.9 s | 8.7 s | 33.7 s | 1.95 | 25.9 s | 2.42 |
| fix1 | 2.8 s | 8.4 s | 25.5 s | 1.60 | 18.3 s | 2.08 |
| fix2 | 2.5 s | 8.4 s | 24.5 s | 1.55 | 17.9 s | 1.95 |

source, lex, parse, resolve and hir are linear (exponents 0.5 to 1.4, times below 0.6 s). own is 0.7 to 1.8 and build 0.4 to 1.5: too noisy to call more than "above linear at times".
**typeck stays quadratic after both patches because of cause 9.**

Ordinary programs, five runs at `-O1`: `hello` 0.03 s, `json_fmt` 1.8 s (spread 4 to 16 %) with all three compilers, 11 and 39 MB peak. The patches change nothing there, in either direction.

At `-O0`, three runs: `json_fmt` 1.8 s with `base` and 1.9 s with `fix2` (spread 12 and 7 %), `hello` below the clock's resolution. Optimisation is not where small programs spend their time.

**Same decisions.** `check` with `base` and `fix1` gave the same exit code and the same bytes on 1598 test files: all of tests/ui, and those of run, std, conformance, typeck and comptime that mention static mut, forbid_unsafe, sandbox,
comptime, @intrinsic or spawn. (111 of them were first run with flags that `check` refuses; I repeated those without flags.) Two extra projects read a `static mut` as first, middle and last item and from another module, with and without
`@forbid_unsafe`: same 6 and 10 error lines with `base`, `fix1` and `fix2`. `fix2` has not been compared over the 1598 files.

**What is left with fix2** (111 s): own 33 s and build 53 s. Causes 6, 7 and 8 are the largest single places; after them the profile is flat. The changes for 7 and 8 were not measured.

## 5. Ranked speed-ups
Ranked by gain for the risk. "Self-build" is the CPU time of one compile of the bundle.

| rank | what | gain | status | risk |
|---|---|---|---|---|
| 1 | fix1: collect the `static mut` items once (T799e, on the board) | 702 -> 161 s | measured | low to middle: safety check, same decisions needed |
| 2 | fix2: four more item walks replaced by an index (T799f, on the board) | 161-166 -> 111 s | measured, one run | **open crash, section 8**; otherwise low |
| 3 | Do not run the third build when A and B are the same file (section 7) | one self-build per gate, 265 to 1055 s wall in the logs | from logs | low: keeps the proof except for non-determinism |
| 4 | Index `impl`s by self type for method calls (cause 9) | 1600 `impl`s: at most about 12.7 of 25.4 s (50.1 % of the whole run, 63.4 % of its first 20 s); self-build nearly nothing | estimated from samples | middle: ambiguity rules and order of diagnostics |
| 5 | Causes 6 to 8: function index in the LIR builder, cheaper clearing, word-wise merge | 111 s -> about 90 s | estimated from the profile | low |
| 6 | Parallel lowering of functions (section 6) | at most about a quarter of 111 s with 2 threads | estimated | high |
| 7 | Reuse per module (section 6) | large for edit and rebuild, nothing for the fixed point | estimated | high |

## 6. Module reuse and parallel work
- **What blocks reuse now:** `compiler/incremental/*` and `compiler/parallel/*` exist but no driver file uses them; `--jobs` is parsed and then ignored by `build`. The self-build compiles one bundle, a single file, so a module is not a unit that could be
  reused. It would need a build from the real module tree.
- **What reuse could save (estimate, fix2):** source to typeck take 27 s of 113 s and need the whole program. own and build (87 s) work function by function and could be skipped for unchanged functions. A rebuild after a change in one module would then cost
  roughly 30 to 45 s instead of 111 s. Inlining and other passes across functions make "unchanged" harder than a hash of the function's source; the key must cover inlined callees.
- **Precompiled std:** a program without imports compiles in 0.03 s, `json_fmt` in 1.8 s. I did not measure which part of the 1.8 s is std. The gain can only be a part of that; not worth a task now.
- **Fixed point:** it must compile everything, so reuse never helps there. Ranks 1, 2, 3 and 5 do.
- **Parallel lowering:** about half of `build` (26 s) is lowering one function at a time. With perfect scaling, two threads save 13 s; with own as well (33 s), about 30 s. The type interner, the caches kept in the arena and the arena itself are
  shared and not thread-safe. On 16 GB, memory is not the obstacle (peak below 1 GB); the other agents' load is: two gates already use all cores.

## 7. Full compiles that a gate repeats
- A seeded build compiles the compiler three times: A = seed(source), B = A(source), C = B(source), and requires B = C. If A and B have the same bytes, C is the same program on the same input: it can only differ if the compiler is not deterministic.
  In **all 20** A/B pairs in `_workspaces/artifacts/*.log` the two are identical. In T559a's log (54 min) the third build took 1055 s of 3257 s.
- **What skipping C loses:** two things. (1) The only test that the compiler is deterministic on its own 10 MB source; (2) a test that the output does not depend on the build directory. (2) is not really lost: A and B are built in two different directories
  and agree. For (1), what remains per gate is A = B itself, two runs in different processes, but by two different programs unless seed = A. Repeated builds of small programs are still compared at `-O0` and `-O1` by
  tests/perf/build_scaling/qa_time_passes_and_determinism.test (128 functions, invariant INV-DET-004), and tests/build/low_memory checks its own mode. **No other test builds the whole compiler twice with the same compiler**, so C has to stay
  in the periodic full runs and phase gates. An address-dependent order that shows only on a large input would then be found up to 25 tasks later.
- T559a's log has seed = A as well (a std change that did not change the compiler). Then A and B are the same program on the same input, B already tests for non-determinism, and C adds nothing at all.
- axiom0 also builds stage 1 whenever a source changes (140 to 560 s). It exists for the smoke guard. I found no way to drop it without giving that guard up.
- The task gate itself is not the large part: T558a's took 1392 s, with 647 of 1341 results from the cache.
- The compiler cache is already keyed by the inputs, so a second build of the same sources is reused.

## 8. Open: one crash of the compiler with fix2
Not explained; it stays a condition of T799f.
- **What happened** (2026-12-24, between 13:12 and 13:23): `c2.exe` (fix1 + fix2, built at `-O1`) ended with 0xC0000005 while compiling the bundle with both fixes (`b2.ax`), command `build b2.ax -o out.exe -O1 --std-root head/std --stack-reserve
  67108864 --time-passes`. The series was meant to compare it with
  `c2_O2.exe`, but the two are byte-identical (section 1), so it was a repetition of one program on one input. The tool names `c2.exe` as the one that failed, which makes it run 1, 4 or 5 of six; it stopped there and kept neither the run number nor the output.
  Runs before it, if any, had succeeded.
- **Memory:** not recorded at the moment of the crash. A few minutes later 0.55 GB of commit was free, and `bash` failed to fork with 0xC000012D (commit limit).
- **Against a defect of fix2:** the same compiler had compiled the same input to an executable shortly before (`-O2`, which is the same request) with exactly the bytes that the `fix1` compiler gives, had compiled it to an object, and had compiled `b1.ax` to
  the expected bytes. Under a commit limit (job object, 20 MB, the 1x program of section 4, which needs 31 MB),
  `base` and `fix2` both end with 0xC0000005 and no message; with 40 MB or more both succeed. So running out of memory gives this exit code, with or without the patch.
- **Why that is not enough:** the limit was tried on a small program, not on the bundle, and nobody has repeated the failing command.
- **To close it:** `tools/bench/compile_speed/mem_limit.py 700 c2.exe build b2.ax ...` must give the same exit code, and `mem_limit.py 0 ...` ten clean runs with the same sha256 with at least 2.5 GB free. Inputs in the scratch folder of T799 (see T799-report.md). If one of the
  ten crashes, first suspects are the new maps in `PipelineCtx` (field order, freeing in `pipeline_ctx_free`).
- Side finding: a compiler that cannot allocate should say so and exit with an error, not with an access violation. Small task of its own.

## 9. To finish the measurements when the machine is free
`tools/bench/compile_speed/compile_speed.py` waits for 2.5 GB before each run.
- `-O0`: `--compiler base=... --compiler fix1=... --workload bundle --bundle b1.ax --opt O0 --runs 1` (about 15 minutes); it also compares the bytes.
- Repeat of `fix2` without the sampler: `--compiler fix1=c1.exe --compiler fix2=c2.exe --workload bundle --bundle b1.ax --runs 3` (about 14 minutes).

## 10. Draft tasks for the architect
Common condition for A, B, C and E (D has its own): the compiled bundle is byte-identical at `-O0` and `-O1`, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, and `check` gives the same output on every file of `tests/ui`.

### (T799e, exists) fix1
`_workspaces/parked/T799/fix1-v2.patch`. Checked by T799: see section 4.

### A. (T799f, exists) Index instead of item walks in the driver and the type checker
- **Goal:** the four walks of causes 2 to 5 cost linear time. Starting point: `_workspaces/parked/T799/fix2.patch`.
- **Files:** compiler/driver/pipeline.ax, compiler/types/check/items.ax, compiler/typeck_traits/session.ax. Wait for the tasks with open work in the first two.
- **Acceptance:** section 8 closed; CPU time of a self-build at least 25 % below that with T799e alone, alternating runs with `tools/bench/compile_speed`; the common condition; a test for a `comptime` parameter call, a spawn in an impl method and an `@intrinsic` in an impl.
- **Trap:** the compiler sorts struct fields. `address_of(x.first_field) as *T` breaks silently when a field is added (this happened in the first fix1).

### B. Method calls do not walk all impls (opus, gate sonnet)
- **Goal:** the cost of a method call does not depend on the number of `impl`s in the program (cause 9).
- **Files:** compiler/types/check/patterns.ax, compiler/types/check/calls.ax, compiler/traits/solver.ax.
- **Scope:** resolve the self types of the `impl`s once per state of the item list; find candidates by the head type of the receiver, and keep blanket and generic `impl`s in a list that is always tried. Order of candidates, the ambiguity error and
  the preference for the concrete default-method instance stay as they are.
- **Acceptance:** `compile_speed --workload scale`: typeck exponent from 2x to 4x at most 1.4 (now 1.95), typeck of 4x at least three times faster; the common condition.

### C. Growth guard for typeck (sonnet, gate sonnet)
- **Goal:** a new quadratic place in typeck fails a test. T517 made the self-build five times slower and nothing noticed.
- **Files:** tests/perf/typeck_scaling (like tests/perf/own_scaling). T799e already asks for a guard for its own lookup; merge the two.
- **Acceptance:** two program shapes, one with many path expressions and one with many `impl`s; typeck(4N)/typeck(N) at most 8, metric as in own_scaling; it fails on 08b5e34e for both shapes and passes after T799e and B.

### D. The seeded build skips a compile that cannot tell anything (sonnet, gate opus)
- **Goal:** if A and B are byte-identical, take C = B without compiling.
- **Files:** tools/bootstrap.py (`run_seeded_for_opt`) and its tests, the full-run procedure. This changes what `FIXED-POINT` proves, so the architect must decide it (ADR).
- **What is lost:** the only test for non-determinism on the compiler's own source (section 7). Therefore: `--full-fixed-point` always builds C, and every periodic full run (both tiers) and every phase gate uses it.
- **Scope:** print `STAGE3 PROVEN (A == B)`, so that a log never claims a build that did not run; the manifest of stage 3 records the same.
- **Acceptance:** a seeded build with A = B runs two self-compiles instead of three; with A != B (a fixture) it still runs three and refuses B != C. Output byte-identical: on the same sources, the stage 2 and stage 3 binaries have the same sha256
  with the shortcut and with `--full-fixed-point`, at `-O1` and, where the build makes it, at `-O0`.

### E. Cheaper bookkeeping in own, drop and LIR (sonnet, gate sonnet)
- **Goal:** causes 6, 7 and 8.
- **Files:** compiler/lir/builder.ax, compiler/backend/session.ax, compiler/mir/drop.ax, compiler/verify/verifier.ax.
- **Scope:** function lookup through the symbol cache that compiler/backend/session.ax has already; clear only what was written, or use an epoch; merge verifier states by words. The verifier checks exactly the same facts.
- **Acceptance:** CPU time of a self-build at least 12 % lower than before the task; the common condition.
- **Trap:** the interpreter rejects misaligned word access through raw pointers, so rows must be aligned to 8 bytes.
