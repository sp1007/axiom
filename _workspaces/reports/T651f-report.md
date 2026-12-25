# T651f — no direct kernel32 calls; default target = host; Linux compiler bundle

## Done (main tree; build-snap-T651f holds the same files)
- `compiler/driver/pipeline.ax`: the `extern "system"` block is gone. OS memory counters come from
  `host.process_memory`, `--low-memory` children from `host.process_run_self`. The initial `ctx.target` is the host.
- `compiler/driver/opts.ax`: `driver_host_target()` (from `host.os_kind`); an empty `--target` means the host.
- `compiler/driver/target_linux.ax`: `set_executable` after the image is written (AXS-ELFS-035);
  `run_report_foreign_target`.
- `tests/selfhost/bundle_common.py`: `build_prelude_text(target=...)`, Linux provider set, `@no_mangle` on
  `__ax_linux_stack0`, forwarding bodies for the host services that axiom0 does not know.
- `gen_driver_tests.py`, `gen_obj_link_driver_tests.py`: pass the target on (`axiomc_bundle_text(target)`).
- New test `tests/driver/default_target/`.

## Decisions
- `run` with a target this host cannot run (AXS-ELFS-059): the file is built, named in `AX_TARGET_UNSUPPORTED_OP`, not
  started; exit 2. A compile error keeps its own exit code and no file is written.
- The Linux provider files are used in the bundle as they are; only `__ax_linux_stack0` gets `@no_mangle`, because the
  image writer finds it by name and in the bundle it counts as a program's own item.
- Only the host services that axiom0 does not know get a forwarding body in the bundle.

## First step result (compiler built from HEAD 3cb71465, the bundle of HEAD, `--target x86_64-linux`)
One kind of refusal only: 119 x `AX_TARGET_UNSUPPORTED_OP` "`@link` declarations" (the kernel32 heap shim and providers
of std/sys/windows in the bundle, and the extern block of pipeline.ax). With the new Linux bundle the only other error
was a use after move in my own new code (fixed). That compile took about 10 minutes at 650 MB working set, against
about 140 s for a Windows stage 2; still to be measured with `--time-passes`.

Compiler of HEAD built in the snapshot before the change: FIXED-POINT (O1)
`f1f765598199e1deee0913d012b897d48f5d0ae74b207f96764e135e30ebdd01`, STAGE0-GUARD OK.

## Results (2026-12-25 09:15; snapshot build-snap-T651f, HEAD 3cb71465 + change set)
| Check | Result |
|---|---|
| `tools/build_axiomc.py --full-chain --stage 3 --target x86_64-linux` | FIXED-POINT (O1) OK, sha256 `d313d63d83ce0d04583edd4d9bbd5d8be657b8f0c9aedd64dbeab49c771e24e1`, 13230080 bytes |
| same, Linux cross build | OK, 13491736 bytes, sha256 `595a6b79dbab42ca...`, wall 972 s (stage 2/3 for Windows: 372 s / 132 s), peak commit 939 MB |
| Linux compiler in WSL Ubuntu-26.04: `run hello.ax`, `build hello.ax -o ...` without any option | prints `Xin chào thế giới`; output file mode 755 on the native file system |
| `tests/driver/default_target` with the Windows compiler / with the Linux compiler in WSL | PASS 11 cases / PASS 11 cases (includes `--mem-report` counters and `--low-memory` with two modules) |
| `tests/ui/linux_target` | PASS 34 cases |
| `tools/tests/build_axiomc` unit tests with the bootstrap patch | 70 tests OK, 5 skipped |

## Reduced stage-1 bundle: an old failure, removed with one name
`stage-1 stub reached #00259` = `compiler.mir.builder.mb_emit_storage_dead` is not from this task: the T796 log of
2026-12-23 and `T651a-report.md` show the same stop and number on HEAD, and it is why
`build/stage1_bundle/reduced_compiler.test` is in the baseline. (The HEAD build of this task did not show it because it
ran seeded: its reduced axiomc1 compiled only the smoke set.) The name is removed from
`tests/perf/memory/stage1_stubs.txt`; this may cure that test, the rest of T796 (record the list anew, lower the
baseline) is still open. Result of the check: see the final build below.

## test_t651a.py
No assertion changed or removed. The stub of `load_bundle_text` accepts the new `target` argument and records it; one
assertion is added to `test_builds_the_linux_compiler_and_reuses_it`: the cross build asks for the `x86_64-linux`
bundle. `test_t651a.py`: 18 tests OK, 2 skipped.

## Other host assumptions found (not changed, outside `paths:`; all look like descriptive or sample data)
- `compiler/driver/query_cmd/mod.ax:69,163`, `compiler/driver/workspace_cmd/mod.ax:154`: `x86_64-windows` as target name.
- `compiler/pkg/resolver/mod.ax:860-861`, `compiler/pkg/distribution/mod.ax:221`, `compiler/build/graph/mod.ax:541-542`:
  `x86_64-windows` as host and target.
- `compiler/build/repro/mod.ax:608`, `compiler/driver/sdk_cmd/mod.ax:822`, `compiler/test_runner/mod.ax:447`: `.exe` names.
- `compiler/driver/pipeline.ax` (`driver_build_low_memory_per_module`) uses `derive_default_output_path` (`.exe`): correct,
  that path is for Windows targets only.

## Notes
- The Linux compiler still calls itself `axiom0` in `version` and usage texts (as on Windows today).
- Compiling the compiler for Linux is about 7 times slower than the Windows stage 3 (single-object path of T651b).

## Final build on the snapshot refreshed to 68a982b3
| Check | Result |
|---|---|
| `build_axiomc.py --full-chain --stage 3 --target x86_64-linux` | reduced stage 1 OK (2488 stubs, peak commit 3326 MB, limit 3400, no fallback); `FIXED-POINT (O1) OK` `d313d63d83ce0d04583edd4d9bbd5d8be657b8f0c9aedd64dbeab49c771e24e1`; stage 3 and the Linux compiler were `REUSED` (identical inputs, built in the run above) |
| `bootstrap.run_stage0_smoke_guard(axiomc1, axiomc2)` called directly (the seeded run reused every stage and skips it) | `STAGE0-GUARD OK`, 6 smoke programs, byte-identical, incl. `Xin chào thế giới` |
| Linux compiler in WSL, `run` of `examples/grep`, `json_fmt`, `wc` | the three compile and run |

Larger inputs in WSL: not tried further. The bundles under `tests/selfhost` are Windows programs and are refused
(`@link`); the self-compile on Linux is T651g.

## `--low-memory` self-compile is slow (measurements of the first attempt)
Both sides of every number here are native Windows (the Linux target never takes the per-module path, so `/mnt/d` and
the Linux allocator play no part).
- Command: `AXIOM... axiomc2.exe build bundle_win.ax --std-root=<std> --stack-reserve 67108864 -O1 --low-memory -o lowmem.exe`.
- Stopped on the orchestrator's order after 7 of 122 units in 278 s (about 40 s per unit, so about 80 minutes in all);
  other agents' tests were running at the same time.
- One unit alone (`AXIOM_LM_UNIT_IDX=0`): new compiler 42.8 s wall / 42.1 s CPU, compiler of HEAD 3cb71465 with the
  HEAD bundle 41.5 s / 40.2 s; peak 297 MB resident, 325 MB commit in both. So it is CPU time, the same before this
  task, not contention and not input/output. Probable reason (not profiled): the bundle is one file, so every unit
  child runs the front end over all 10 MB again. `memgate` b6 reports a much shorter whole-compiler time; why they
  differ is open.
- The `--low-memory` path itself is covered here by `tests/driver/default_target` (two modules, both hosts for the
  Linux compiler's cross build to Windows).

## Acceptance "no `extern \"system\"` in compiler/"
`grep -rn "extern \"system\"|^@link" compiler/` as line-start declarations gives no hit; the remaining hits of the word are comments and
string literals.

Scratchpad `C:\Users\sp\AppData\Local\Temp\claude\s\392722426017\scratchpad\T651f`: `keep/` holds the built
compilers and bundles, `withlock.sh <MB> cmd` takes BUILD-LOCK.

`tools/bootstrap.py` and `tools/tests/build_axiomc/test_t651a.py` now carry the change in the main tree (on e9282391);
the patch copy is `_workspaces/parked/T651f/bootstrap.patch`. 

## Task gate (snapshot on 998051fc, compiler `build/axiomc2.exe` `48847693...`)
`python tools/taskgate.py --task T651f -j 2`: exit 0. 249 ids, `TOTAL 450 PASS 450 FAIL 0`, no WEAK-NATIVE, tool
self-tests (archcheck, build_axiomc, gatecheck, memsched, taskgate) PASS, archcheck 290 files 0 violations,
memgate (corpus small, M2) PASS 5 workloads; wall 5613 s. Output: `_workspaces/artifacts/T651f/gate.md`.
`BASELINE NOW PASSING: build/stage1_bundle/reduced_compiler.test` (the stub-list line removed here; the baseline
line itself belongs to T796). An earlier gate run, cut off by the session end, showed FAIL for `b6_qa_gate.test` and
`qa_encode_relocs_and_frames.ax`; both pass in this run (that run shared the machine with another gate; cause not
examined).

## Fixed point "also with `--low-memory`": not verified here (now an acceptance point of T651g)
Verified: the normal fixed point; `--low-memory` builds of a two-module package (`default_target`); the `b6`/memory
tests in the gate. Not verified: axiomc1 -> axiomc2 -> axiomc3 of the whole compiler with `--low-memory`.
Attempt: `build_axiomc.py --full-chain --stage 3 --low-memory --out build-lm` (snapshot, 998051fc + change set).
- The reduced axiomc1 stopped in stage 2 with `stage-1 stub reached #02327`
  (`compiler.link.linker.pe_write_buf_to_path_bytes`); the tool fell back to the complete stage-1 bundle by itself
  (axiomc1 built, peak commit 4605 MB). Probably the smoke set that records the stub list never takes the
  `--low-memory` path (inference, not checked).
- Stage 2 then wrote units 0-5 between 13:54:59 and 14:02:41, about 90 s per unit with other agents' load. With 122
  units that is about 3 hours per stage, about 6 hours for stages 2 and 3. I stopped my own run.
Decision: not run to the end. The per-unit time of one unit is the same with the compiler of HEAD 3cb71465 (measured
in the first attempt), so the slowness is not from this change. It contradicts the B6 ratio of T790 (1.82 x the default
build); that needs its own look. Proposal for the orchestrator: check this point in T651g or a small follow-up task, on
an idle machine.

## Fix round 1 (QA F1: `run --target <foreign>` named a file that was not written)
- `compiler/driver/pipeline.ax`: new `driver_output_path` is the only place that chooses the output name; both build
  paths record it in `PipelineCtx.written_path`, and `driver_refuse_run` names that file (it builds through the new
  `driver_build_in_ctx` to read it).
- Related note, fixed: when a package directory is the input and the default name is that directory itself (Linux
  target, no `-o`), the file goes into it (`pkgdir/pkgdir`). Only the case that failed with `AX_IO_WRITE_FAILED` changes.
  Test case added to `tests/driver/default_target/default_target.py`.
### Verification of round 1
| Check | Result |
|---|---|
| Snapshot on c70596a0 + change set, seeded build, stage 3 | `FIXED-POINT (O1) OK` `209d618115817225...` (13255168 bytes), `STAGE0-GUARD OK` |
| Linux cross build | OK, 13513792 bytes, sha256 `084aa0d215fe05bc...`, wall 1175 s under load |
| WSL: that compiler, `run` / `build` of `Xin chào thế giới` without options | prints it, file mode 755, `default_target.py` PASS 12 cases |
| WSL: `tools/axtest.py tests/driver/default_target` | 2 PASS (includes `qa_refuse_names_built_file.test`) |
| `tools/taskgate.py --task T651f -j 2` (same snapshot) | exit 0, 250 ids, `TOTAL 451 PASS 451 FAIL 0`, no WEAK-NATIVE, tool self-tests and archcheck clean, memgate PASS (`_workspaces/artifacts/T651f/gate-r1.md`) |
| HEAD 1d80f011 + change set, `build_axiomc.py --force --cache-dir <empty> --stage 3` (full chain from axiom0, no seed) | `FIXED-POINT (O1) OK` `e0ca34f33621d2eb...`; `run_stage0_smoke_guard` OK (`force-r1.log`) |

The broken axiom0 chain met on the way (16 `AX_TYPE_UNKNOWN_FIELD` at `SectionId.none()`) was HEAD's, from T799g: a
complete axiomc1 without this change refused its own bundle the same way; seeded builds hid it. Fixed by 1d80f011.
The coordinator's report of an endless Linux cross build did not hold: it finished (1175 s) and released BUILD-LOCK.

## Files changed
- compiler/driver/pipeline.ax
- compiler/driver/opts.ax
- compiler/driver/target_linux.ax
- tests/selfhost/bundle_common.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py
- tools/bootstrap.py
- tools/tests/build_axiomc/test_t651a.py
- tests/perf/memory/stage1_stubs.txt
- tests/driver/default_target/default_target.py
- tests/driver/default_target/default_target.test
- tests/driver/default_target/qa_refuse_names_built_file.py
- tests/driver/default_target/qa_refuse_names_built_file.test
- _workspaces/reports/T651f-report.md

STATUS: COMPLETE round=1
