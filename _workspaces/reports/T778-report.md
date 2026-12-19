# T778 — E18.8 `--mem-report`: per-stage arena bytes and process peak memory

Owner: axiom-frontend. ADR-0064 D5/D6, SPEC-76 AXS-MEM-001 (section 4 fields `peak_arena_bytes` / `peak_mem`).

## Summary

`axiomc` now has a `--mem-report` option. After every pipeline stage (and the build sub-phases already timed by
`bt_add`) it records one sample: the deterministic `arenas` counter (sum of `arena_bytes_requested` of every arena the
`PipelineCtx` owns, with the per-arena split) and the OS counters of the process (peak working set, peak private
commit). The report is printed once, after the command, into the stdout buffer where `--time-passes` writes:

```
mem: <stage> arenas=<bytes> lex=.. parse=.. resolve=.. hir=.. mir=.. backend=.. thir=.. sess=.. proj=.. ws_peak=<MiB> commit_peak=<MiB>
```

Lines come in pipeline order (`source lex parse resolve hir typeck own [run] mono build`), then the `build.*`
sub-phases (`mir collect consts lir_encode obj_final link_write`), then `mem: total ...` (which adds
`peak_rss=<MiB>` = `max(ws_peak, commit_peak)`, the ADR-0064 D1 metric). Deterministic fields come first; the T779 slot
(`heap_live=` / `heap_peak=`) is the function `mem_push_heap_fields` in `pipeline.ax` (prints nothing today), placed
between the arena fields and the OS fields.

With `--json` and `--time-passes` (or `--mem-report`) the same samples are printed as one SPEC-76 section 4 document
(`schema` 1, `kind` `time_passes` / `mem_report`, top-level `peak_arena_bytes` and `peak_mem`, per-stage
`peak_arena_bytes`, `arenas`, `ws_peak_bytes`, `commit_peak_bytes`, `elapsed_us`). Without the flags nothing is
sampled, formatted or printed (`mem_on` false, `mem_samples` null; the only change on the normal path is one
`if ctx.mem_on` in `bt_add`).

### What `arenas` counts (the arenas the context owns)

`lex_res.arena` (lex), `parse_arena`, `resolve_arena`, `hir_arena` (HIR and mono instances), `mir_arena`,
`backend_arena`, `thir.interner.arena` (thir), `sess.arena` + `sess.interner.bytes` + `sess.source_db.arena` (sess),
`proj.arena` (proj: paths, manifest, std index). `arenas` is the sum; it is `bytes_requested` (what was asked of the
arena, not chunk slack, and not heap memory held outside arenas such as Vec/HashMap buffers or the COFF/PE buffers).

### Sub-phase lines

`bt_add` is called once per function, so a sub-phase line is a sample taken *inside* the build stage (arenas are read
on every call, cheap; the OS counters only on the first call of a group and then every 64th call, because a syscall per
function would distort the run). Therefore `build.*` arenas lie between the `mono` and the `build` line, and the OS
fields of a sub-phase are "process peak at the last sample inside that sub-phase". `build.link_write` is sampled at the
end of the build (after the PE link and the file write), so its OS peaks show what link+write cost; its `arenas` equal
the `build` line.

## Files changed
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- std/process/memory.ax
- tests/run/mem_report/mem_report.test
- tests/run/mem_report/check_mem_report.py
- tests/run/mem_report/process_memory.ax
- tests/run/mem_report/fixtures/hello.ax
- tests/run/mem_report/fixtures/type_error.ax
- tests/run/mem_report/fixtures/empty_main.ax
- _workspaces/T778/hello_O0.mem.txt
- _workspaces/T778/hello_O1.mem.txt
- _workspaces/T778/json_fmt_O1.mem.txt
- _workspaces/T778/intrinsic_ops_O1.mem.txt
- _workspaces/T778/gen_large_O1.mem.txt
- _workspaces/T778/selfbuild_O1.mem.txt
- _workspaces/T778/selfbuild.summary.txt
- _workspaces/reports/T778-report.md

`compiler/driver/perf_telemetry`, `tools/affected_map.txt` and everything under `locks:` were not touched (see
"Paths / locks needed" below).

## Implementation notes

- `compiler/driver/opts.ax`: `DriverOptions.mem_report` (init/reset) and the boolean option `--mem-report`
  (`sv_is_opt_mem_report`, 12 bytes; `--mem-report=x` is a usage error like the other boolean options). The help text
  is deliberately unchanged: the axiom0-vs-port parity goldens compare it byte for byte.
- `compiler/driver/pipeline.ax`: new section "1b" (`MemSample`, `pipe_mem_*`, `mem_push_*`, JSON writer),
  `PipelineCtx.mem_on / mem_samples / mem_peak_arenas`, samples in `pipeline_run_stages` (after each stage), in the
  inspect THIR path (own stage), at the end of `driver_execute_build_into_ctx` (`build`, `build.link_write`) and
  `bt_add` (sub-phases); `pipe_mem_finish` runs in the four wrappers (`inspect`, `check`, `run`, `build_into`) while the
  context is still alive. The three `time_passes` print sites now read `dopts.time_passes && !dopts.json` (see
  "Behaviour change").
- `std/process/memory.ax` (new, `module std.process.memory`): `ProcessMemoryInfo { working_set, peak_working_set,
  private_bytes, peak_private_bytes }`, `process_memory_info()` (kernel32 `K32GetProcessMemoryInfo` through direct FFI,
  SPEC-50; all-zero on failure), `process_memory_peak_bytes()` = `max(PeakWorkingSetSize, PeakPagefileUsage)`.
  Native-only: the oracle does not run FFI (ADR-0002) and reports its "FFI not in oracle" diagnostic if the function is
  called under the interpreter; the driver reaches its own copy only behind `--mem-report`.

## Tests (tests/run/mem_report)

Structural checks, no exit-0-only evidence:

- `mem_report.test` -> `check_mem_report.py`:
  1. `check --mem-report` prints exactly `source lex parse resolve hir typeck own total`, every line matches the line
     grammar, `arenas` = sum of its nine parts, arenas non-decreasing over the stages, `ws_peak` and `commit_peak` > 0,
     the deterministic prefix of every line is identical across two runs, `total == own`, lexing grows the arenas, an
     empty `fn main() {}` has fewer arena bytes than `hello.ax`, stderr empty.
  2. `build --mem-report`: stage order up to `build`, required `build.mir`, `build.lir_encode`, `build.obj_final`,
     `build.link_write`, `total` last, sub-phase arenas inside `[mono, build]`, determinism across two runs, the
     executables built with and without the flag are byte-identical (sha256) and the program prints
     `Xin chào thế giới`; the build without the flag prints nothing.
  3. `peak_rss` of the total line = `max(ws_peak, commit_peak)`.
  4. `run --mem-report` keeps the program output first and then the mem lines (ending with `total`).
  5. A type error: exit 1, the stages that ran (up to `typeck`) plus `total` are reported, the diagnostic stays on stderr.
  6. JSON: `--time-passes --json`, `--mem-report --json`, `--time-passes --mem-report --json` each give one line that
     `json.loads` accepts, with `schema` 1, the right `kind`, positive `peak_arena_bytes` / `peak_mem` / `arenas`,
     per-stage `peak_arena_bytes` non-decreasing and equal to the overall value at the last stage, `ws_peak_bytes` > 0,
     deterministic across two runs and equal to the arenas of the text report; the build JSON ends with
     `build.link_write`.
  7. `--time-passes` alone is unchanged (`time:` lines, no `mem:`); both flags together print both reports.
  8. `--mem-report=1` is exit 2 naming the option; no flag, no output.
- `process_memory.ax` (`// modes: native`, reason: direct FFI is native-only, ADR-0002): counters > 0, peaks >= current,
  `process_memory_peak_bytes` consistent, +48 MiB growth after touching 64 MiB, peaks stay and the commit falls after the
  free. Output and exit code are compared exactly (`stdout:` + `exit: 0`).

Results in `build-snap-T778` with the self-built `axiomc2.exe` (snapshot of T778): `axtest --filter run/mem_report`
= 3 PASS (`mem_report.test`, `process_memory.ax` native and native-O1). The existing non-selfhost driver tests all pass
with the new compiler (`driver/time_passes`, `options`, `json`, `help`, `check_*`, `build_ok`, `build_emit_obj`,
`build_stack_reserve`, `unknown_opt`, `version`, `features`, `inspect`, `no_args`, `run_ok`, `run_interp_args`,
`dep_file/*` 17 tests, `std_loader_determinism` 7 tests: all PASS).

## Round 0 results

| Check | Result |
|---|---|
| `build_axiomc.py --stage 3 --opt both` (snapshot, seeded; A = cached seed(new sources), B = A(src), C = B(src)) | OK: O1 fixed point `dd6209aa6911a631...` (axiomc2 == axiomc3, 12,058,112 bytes), O0 fixed point `fe507b692165199f...` (26,487,808 bytes); STAGE0-GUARD OK for O1 and O0 (axiomc1 and B build byte-identical exes on 6 smoke programs incl. `Xin chào thế giới`) |
| axiom0 -O1 and -O0 compile of the new sources (stage 1) | OK (axiomc1 45 MB) |
| Output without the flag byte-identical | sha256 of the exe built by the pre-change cached compiler (`axiomc2_O1_5484410db7aa40f0`), by the new compiler, and by the new compiler with `--mem-report` are equal for hello, `json_fmt`, `intrinsic_ops`, `gen_large` 10k at `-O0` and `-O1` (8 of 8 equal). The self-build with `--mem-report` produced `axiomc3` with the same sha256 as `axiomc2` (`dd6209aa...`) |
| `--mem-report` self-build run | rc 0, see baseline |
| `selfhost/driver/qa_driver_light.ax` (bundle of the new `opts.ax` / `pipeline.ax`, interp, native, native-O1) | 3 PASS. The heavier selfhost groups and the full task gate are left to the QA gate in a fresh snapshot |
| The mutation check of the native `process_memory.ax` expectations | not run: the test compares the printed lines and the exit code (distinct code per failing check), so a wrong counter fails natively |

## Baseline (ADR-0064 corpus, measured with the T778 self-built `axiomc2 -O1`)

Machine: 16 GB RAM, 8 logical CPUs, Windows 11; free physical RAM before each run 8.4-8.6 GB (see
`selfbuild.summary.txt`); another task's gate (T780, light tests) ran concurrently during the self-build; no other
compile was running. Compiles ran one at a time. Wall times are indicative. External peaks come from
`PROCESS_MEMORY_COUNTERS` read by the parent after `wait` (the same helper as `tools/bootstrap.py`) and agree with the
compiler's own `total` line. Raw outputs: `_workspaces/T778/*.mem.txt`.

| Workload (flags `build -O1` unless stated) | wall | arenas total | peak WS | peak commit |
|---|---|---|---|---|
| hello (`tests/run/mem_report/fixtures/hello.ax`) | 0.0-0.2 s | 0.25 MiB | 11.7 MiB (-O0: 11.5) | 2.4 MiB |
| `examples/json_fmt/main.ax` | 2.3 s | 45.5 MiB | 72.2 MiB | 64.2 MiB |
| `tests/run/numeric/intrinsic_ops.ax` (5,892 lines) | 3.3 s | 380.6 MiB | 438.6 MiB | 434.9 MiB |
| `gen_large.py --lines 10000 --seed 1` (9,986 lines) | 0.8 s | 50.8 MiB | 92.3 MiB | 82.6 MiB |
| self-build `axiomc2 -> axiomc3` (bundle, `--stack-reserve 67108864`) | 373 s | 4,420.4 MiB | 5,112.8 MiB | 5,161.6 MiB |

The hello, `json_fmt` and `intrinsic_ops` peaks reproduce the ADR-0064 measurements (24.1 -> 11.7 MiB for hello is the
expected difference: the ADR number used `use std.io.println`, the fixture here uses the builtin `print`).
`gen_large` 10k is the B4 number the ADR left to "T781 measures": 92.3 MiB WS / 82.6 MiB commit.

Arena bytes (MiB) at the end of each stage:

| workload | source | lex | parse | resolve | hir | typeck | own | mono | build |
|---|---|---|---|---|---|---|---|---|---|
| hello | 0.01 | 0.01 | 0.09 | 0.10 | 0.20 | 0.21 | 0.22 | 0.22 | 0.25 |
| json_fmt | 2.25 | 2.25 | 9.89 | 10.14 | 19.62 | 20.42 | 22.62 | 22.62 | 45.49 |
| intrinsic_ops | 0.60 | 0.60 | 15.36 | 15.65 | 31.79 | 32.53 | 98.07 | 98.07 | 380.59 |
| gen_large 10k | 0.24 | 0.24 | 4.30 | 4.33 | 9.64 | 12.06 | 18.94 | 18.94 | 50.84 |
| self-build | 19.93 | 20.21 | 297.49 | 303.45 | 639.33 | 649.42 | 1401.10 | 1401.10 | 4420.39 |

Final arena split in MiB (share of `arenas`); `lex`, `resolve`, `thir`, `sess`, `proj` are all < 1 % of the self-build:

| workload | parse | hir | mir | backend | resolve + thir + sess + proj + lex | peak commit |
|---|---|---|---|---|---|---|
| hello | 0.08 (32 %) | 0.10 (38 %) | 0.01 (6 %) | 0.02 (9 %) | 0.04 (15 %) | 2.4 |
| json_fmt | 7.63 (17 %) | 9.61 (21 %) | 8.49 (19 %) | 16.37 (36 %) | 3.40 (7 %) | 64.2 |
| intrinsic_ops | 14.76 (4 %) | 16.18 (4 %) | 133.43 (35 %) | 214.56 (56 %) | 1.36 (0.4 %) | 434.9 |
| gen_large 10k | 4.06 (8 %) | 5.32 (10 %) | 13.85 (27 %) | 24.75 (49 %) | 2.87 (6 %) | 82.6 |
| self-build | 277.28 (6 %) | 337.45 (8 %) | 1521.67 (34 %) | 2246.99 (51 %) | 36.99 (1 %) | 5161.6 |

### Which arenas dominate the 5 GB self-build

- `backend_arena` 2,247 MiB (51 % of the arenas) and `mir_arena` 1,522 MiB (34 %) = 85 % together. The `backend`
  arena holds 0.4 MiB until the build reaches `build.consts` and 2,247 MiB at the end of `build.lir_encode`:
  that is the LIR + machine IR of every function that is never released (ADR-0064 D3/D4, T782).
- `mir` grows in two steps: 750 MiB at `own` (MIR bodies built for typeck/own) and 1,522 MiB at the end of the build
  (second set built by the build path: 2 x); nothing is released between them (T783/T784).
- `hir` 337 MiB and `parse` 277 MiB (AST) are 14 % together and are alive until the end although only needed until the
  HIR / typeck (T783).
- Peak working set by stage (self-build): 130 MiB after `source`, 399 after `parse`, 759 after `hir`, 1,011 after
  `typeck`, 1,839 after `own`, 2,681 inside `build.mir`, 5,041 at the end of `build.lir_encode`, 5,113 after
  link+write. The working set grows by 2,360 MiB (46 % of the peak) during `build.lir_encode`, about the size of the backend arena.
- Arenas are 4,420 MiB of the 5,162 MiB peak commit (86 %); the remaining ~740 MiB is non-arena heap (Vec/HashMap
  buffers, COFF/PE buffers, interner tables): the part T779 (`heap_live`/`heap_peak`) will make visible. For
  `intrinsic_ops` the arenas are 380.6 of 434.9 MiB (88 %) and the `backend` arena alone is 56 %.
- The jump at `own` for `json_fmt` (WS 39.6 -> 72.2 MiB while arenas grow 2 MiB) shows non-arena heap use in the own
  stage: a candidate for T779.

## Spec deviations / questions

1. **Driver cannot `use std.process.memory`.** The axiomc bundle (`tests/selfhost/bundle_common.py`:
   `build_prelude_text` / `assemble_compiler_modules`) inlines only `std.core.host` (as `host_intrinsics`) and
   `std.sys.windows.*` (as `host_sys_*`); a `use std.process.memory...` from `pipeline.ax` would not resolve. The driver
   therefore carries its own copy of the kernel32 call (`mem_take_os`, same 9-slot `PROCESS_MEMORY_COUNTERS` layout).
   `std/process/memory.ax` exists and is tested, but is not wired into the bundle (outside this task's paths:
   `tests/selfhost/` belongs to the harness). Suggested follow-up for the architect: add the module to the bundle
   prelude and let `pipeline.ax` call it, or make T779 the single provider via a host intrinsic.
2. **`--time-passes --json` changes.** SPEC-76 section 4 says `--time-passes --json` emits the JSON document, but the
   driver printed the human `time:` lines (and the diagnostics JSON on stderr). It now prints the JSON document on
   stdout and no `time:` lines. No test or tool in the repository combined the two flags (searched `tests/`, `tools/`).
   `--time-passes` alone and `--json` alone are unchanged.
3. **JSON stage names** are the driver's pipeline stages (`source lex parse ...`), not the perf-telemetry names of the
   SPEC-76 example (`lex_parse`, `typeck_own_verify`, ...). `compiler/driver/perf_telemetry/mod.ax` (the
   `TimePassesReport` formatter) is not reachable from the driver or the bundle, so it could not be reused; I did not
   edit it. The memory fields required by AXS-MEM-001 (`peak_arena_bytes`, `peak_mem`) are present with the specified
   names and meaning; extra fields (`arenas`, `ws_peak_bytes`, `commit_peak_bytes`, `elapsed_us`) are additive.
4. **Help text not updated** (`axiomc --help` does not list `--mem-report`): the axiom0-vs-port help goldens
   (`tests/selfhost/driver`, built from axiom0's output) compare it byte for byte and axiom0 is frozen. Needs an
   architect decision if the owner wants the option in `--help`.
5. `sess`/`thir` counters: `sess.arena`, `sess.interner.bytes`, `sess.source_db.arena` are summed as `sess`; if a later
   task adds an arena to the context it must be added to `mem_take_arenas` (comment lists them).

## Paths / locks needed

- `tools/affected_map.txt` was **not** edited (`--check-map` does not demand it). The new test group
  `tests/run/mem_report` observes `compiler/driver` and `std/process`; add `tests/run/mem_report` to the
  `compiler/driver` row (and a `std/process` row if one is ever added) so `--affected` selects it. This needs
  `tools/affected_map.txt` under `paths:` (it is under `locks:`).
- `compiler/driver/stages` does not exist; no change there.

## Build procedure notes (for the orchestrator / QA)

- `python tools/build_axiomc.py --out build-T778` (an out dir that is **not** inside a snapshot) makes
  `build_axiomc.py` use the **main tree** as source root ("effective_root = dirname(out)" when that directory has
  `compiler/` and `std/`). My first two attempts therefore bundled T557's uncommitted WIP (`compiler/diag/code.ax`,
  `compiler/interp/interp.ax`, `compiler/own_mir_verify/session.ax`, `compiler/types/check/reflect.ax`) and axiom0
  died with `internal compiler error: TypeInterner: invalid id 0` (0xC0000409) at stage 1. That failure is unrelated to
  T778 (the same bundle built from the snapshot sources compiles with axiom0 at -O0 and -O1); that the WIP was the cause
  is my reading of `build_axiomc.py` (`effective_root`), not separately verified. The builds that count
  were made with `--out build-snap-T778/build` from inside the snapshot, as `axiom-c-stage0` prescribes. The scratch
  dir `build-T778` was deleted.
- Peak memory during my work: axiom0 stage 1 3.6 GB WS / 4.0 GB commit (229 s), seeded A/B/C at -O1 and -O0 about
  5.1-5.2 GB WS (O0: 5.24 GB WS / 5.50 GB commit), always one heavy process at a time.

## Follow-ups noticed

- `arenas` is bytes requested; T782 (per-function backend arena) should report `backend` before/after with this table.
- The `mir` arena holds 1.5 GiB for the compiler build, twice what is live after `own`: T784's MIR release has a large
  easy win.

STATUS: COMPLETE round=0
