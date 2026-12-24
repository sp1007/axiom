# T651e — host services of the compiler and std; paths per system

## Functions (`std.core.host`)

All are `@lang("host_intrinsic")`. The default body is what a stage-1 compiler (axiom0) runs: `-9` ("not available"),
except `os_kind`, whose default `0` (Windows) is true there because axiom0 emits Windows programs only.

| Function | Contract |
|---|---|
| `os_kind() -> u32` | 0 Windows, 1 Linux: the system the program runs on. |
| `link_metadata(path, len, out: *mut u64) -> i64` | The entry itself: no link is followed, trailing separators are not part of the name. 0 or a host error; `out[0]` kind (1 file, 2 directory, 3 other, 4 link), `out[1]` length without trailing separators. Windows: a name Win32 would rewrite (trailing space or dot) is `-9`, as in T651l. |
| `set_executable(path, len) -> i64` | Linux: mode 0755. Windows: returns 0 and does nothing. |
| `process_memory(out: *mut u64) -> i64` | Bytes: `out[0]` resident, `[1]` peak resident, `[2]` committed, `[3]` peak committed. Linux: VmRSS, VmHWM, VmSize, VmPeak of `/proc/self/status` (the "committed" pair includes reserved pages). |
| `process_run_self(name, name_len, value, value_len, out: *mut u64) -> i64` | Starts this executable again with the same arguments and `name=value` added, and waits. 0: `out[0]` exit code (128 + n after signal n), `[1]` signal or 0, `[2]` peak resident, `[3]` peak committed (0 = unknown, always on Linux). `-4`: empty name, `=` in the name, NUL. `-9`: could not start. |

Providers: `os_kind` in `std/sys/{windows,linux}/os.ax` (round 1: nothing else, so a program's own provider never removes it); `process_memory` and `process_run_self` in `std/sys/{windows,linux}/self_process.ax` (their own modules, so that only a program that uses them loads them; round 1); `link_metadata` and `set_executable` in `std/sys/{windows,linux}/fs.ax`. MIR interpreter: `os_kind`,
`link_metadata` and `set_executable` ask the compiler's own host; `process_memory` and `process_run_self` give `-9`; all
five are refused in comptime.

The Windows `process_memory` / `process_run_self` are the code of `mem_take_os` / `lm_spawn_unit_child` of
`compiler/driver/pipeline.ax` (the driver switches in T651f). Differences: the variable is set with the W function,
and a previous value of it is restored instead of removed.

## Uses

- `std.fs.remove_dir_all` uses `link_metadata`; the marker words of T651l are gone from `metadata` and both providers.
  A provider or compiler without the function gives an error (`-9` default body, or an unresolved symbol in a native
  link), never "not a link".
- `std.path`: separator, drive letters and roots follow `os_kind`; on Linux `\` and `:` are ordinary characters.
  `MAIN_SEPARATOR` (a constant, no user in the tree) is replaced by `main_separator()`; `separator()` is new.
- `std.fs.read_dir` builds `DirEntry.path()` with the system's separator.
- `std.process.memory` has no kernel32 block; all counters are 0 where the service is not available.

## Decisions

- `process_run_self` on Linux: `fork` + `execve("/proc/self/exe")` with the original `argv`, an error pipe (CLOEXEC),
  `wait4` for status and peak. The child sets SIGPIPE to the default before `execve`. It does so always: `_start`
  has already replaced whatever the parent inherited, so there is nothing older to keep. A program built by the
  compiler sets "ignore" again in its own `_start`.
- `std/sys/linux/fs.ax` imports `__ax_host_os_kind`: Linux providers are brought in by `use`, and `std.fs` / `std.path`
  need it.
- Comptime: `os_kind` is denied in comptime (the result must not depend on the compiling machine). A `comptime`
  call of a `std.path` function fails at HEAD too (`AX_CONST_OVERFLOW`, QA), so nothing that worked stops working.

## Tests

- `tests/std/host_services`: `services.ax.in` natively at -O0/-O1 on Windows and, through WSL, on Linux: values with
  spaces and Vietnamese text, exit codes 0, 3, 101, a crash (SIGSEGV on Linux, access violation on Windows), child peak,
  bad names, memory growth and peak, `link_metadata`, `set_executable` (on Linux the marked file starts, the other
  cannot), SIGPIPE of the child. `oracle.ax.in` under the interpreter.
- `host_fallback`: reads every host function of `host.ax`, gives the program its own providers and fails if a call
  does not reach its provider. Checked once: a call that runs a default-like body prints `FALLBACK os_kind`.
- `own_process_provider.ax` (round 1): a program with its own `__ax_host_args_count` that uses `std.path`. Before
  the fix: `AX_LINK_UNDEFINED_SYMBOL: __ax_host_os_kind` at -O0 and -O1.
- `qa_host_fn_value.ax`, `qa_host_user_names.ax`: QA's tests of round 0.
- `tests/std/path`: expected lines for both systems; interpreter (Windows), -O0, -O1, Linux.
- `tests/std/fs_links`: unchanged except `fs_provider.ax.in` and its expectation in `fs_links.py`, which drove the old
  marker. The same guarantees for `link_metadata`: the control removes 2; "not available" (`-9`), "a listable path is
  not a directory" and "no answer written" remove nothing.

## Follow-ups

- Lower every `@lang("host_intrinsic")` item by its attribute. Today a new function needs its name in
  `compiler/lir/builder.ax`, `compiler/types/check/items.ax` and `compiler/interp/oracle.ax`; the signature check could
  stay in `items.ax`.
- SPEC-04 AXS-EXT-110 should list the five functions (architect).
- `std.path` cannot be called with a text literal: a function cannot return a view of a `Str`, so callers need one
  `address_of` cast per call (see `tests/std/path/paths.ax.in`). This is against REQ-OWNER-014.
- `__ax_host_open` of `std/sys/windows/io.ax` still cuts long paths (T651m).
- QA follow-up 2: Linux `process_run_self` `out[2]` includes the parent's resident size at the fork (matters for the
  memory report of T651f).
- QA follow-up 3: Linux `process_run_self` returns `-9` when the program started with SIGCHLD ignored, although the
  child ran to its end.
- QA follow-up 4 (already at HEAD): a user environment variable `AX_FT` makes a Windows program fail with 0xC0000005.

## Verification (final, round 1)

Snapshot `build-snap-T651e`: HEAD `ca77c4d8` plus the change set (no listed file differs from the main tree).

- Stage 1 from axiom0 and official build (`tools/build_axiomc.py --stage 3 --opt O1`): `FIXED-POINT (O1) OK`, sha256
  `c66828b85e9b8001c2c4070c7b2d5e9fde7165ef4e729107c9f600c8dad922a0`, `STAGE0-GUARD` OK, `BUILD-AXIOMC` OK.
- `tools/memgate.py --corpus small`: `MEMGATE PASS (5 workload(s))`, **after the baseline was raised** (below).
- `std/host_services`, `std/path`, `std/fs_links` (`--no-cache -j 2`, Windows and WSL): TOTAL 16 PASS 16 FAIL 0 SKIP 0,
  WEAK-NATIVE 0.
- The 104 affected ids (`axtest --id-file r1_ids.txt -j 1`, run by the orchestrator with the same compiler): TOTAL 158
  PASS 158 FAIL 0, log `build-snap-T651e/t651e-r1-ids.log`.
- archcheck: 290 files, 0 violations.

## Memory: the limit was raised (this is not a plain pass)

ADR-0064, amendment 2026-12-24: `b2_json_fmt_O1` `arenas_bytes` 13644037 -> **13979856** (+335819, +2.46 %), by
`memgate.py --update-baseline --allow-raise ADR-0064`. Decided by the orchestrator. No other baseline number changed
(the tool also proposed `heap_peak_bytes` and `rss_mb` of b2; they are kept at their old values).

| `b2` with the final compiler | arenas | heap_peak |
|---|---|---|
| old baseline | 13644037 | 25755543 |
| now | 13979856 (new baseline) | 26031920 (+1.1 %, baseline unchanged, limit +2 %) |

At one same root path, HEAD std gave 13917256 arenas and this task's std 13981782 (+64526); without the split the
growth was about 407000. T799b has to bring the number back to 13644037 or lower. `heap_peak` of b2 has only 0.9 % left.

## Round 1

- Memory: `process_memory` and `process_run_self` moved to `std/sys/{windows,linux}/self_process.ax`.
- `os_kind` in `std/sys/{windows,linux}/os.ax` (QA follow-up 1, a regression against HEAD). The compiler bundle has a
  fixed list of `std/sys/windows` files, so `os.ax` is added to it in `tests/selfhost/bundle_common.py` and
  `interp_opt/gen_interp_opt_tests.py`; without it the official build fails with `AX_LINK_UNDEFINED_SYMBOL:
  __ax_host_os_kind` in `eval_host_service`.
- ADR-0064 amendment and the one baseline number.

### Which round-0 gate results stay valid

The round-0 compiler differs from the final one in `compiler/` only by two commits of other tasks, each gated by its
own task: T558k (`pipeline.ax`, the move check per instance) and T799e (`types/check/unsafe_check.ax`; reported by
that task as byte-identical output, 69 programs without a difference). This task's own `compiler/` change is the same
in both rounds. In `std`, round 1 only moves provider functions into new modules and adds those to the bundle list, so
the round-0 results hold for programs that load none of the moved functions; the programs that do are in the 104 ids.

The round-0 gate log (`t651e-gate.log`) was deleted by my snapshot refresh (untracked files are removed). QA had read
it; its totals and failures are recorded above and in `T651e-qa.md`. No JSON existed.

## Gate (round 0)

`python tools/taskgate.py --task T651e --changed @t651e-changed.txt --compiler build/axiomc2.exe -j 2` in the
snapshot (1795 ids): exit 1. `TOTAL 3769 PASS 3759 FAIL 6 SKIP 4 XFAIL 0`, archcheck clean (286 files, 0
violations), WEAK-NATIVE 29 in the run and 0 in the task's own tests. `MEMGATE FAIL b2_json_fmt_O1`.

The six failed ids, first run and repeat (QA's repeats, one at a time, `--no-cache -j 1 --timeout-scale 6`; same
compiler on both sides; "HEAD" = HEAD sources and std):

| id | first run | repeat T651e / HEAD |
|---|---|---|
| `run/opt_escape/opt_escape_engine.test` | FAIL, probe build with empty output | PASS / PASS |
| `run/opt_alias/opt_alias_engine.test` | FAIL, probe build with empty output | PASS / PASS |
| `conformance/p20/e20_4_hermetic_supply_chain/e20_4_hermetic_supply_chain_oracle.test` | FAIL, probe `--interp` 0xC0000005 | PASS / PASS |
| `conformance/p13/e13_4_security_profiles/ui_forbid_unsafe_and_policy_conflict.ax` | TIMEOUT 10.1 s | PASS / PASS (0.1 s) |
| `driver/dep_file/qa_cache_e2e_rtcreate.test` | TIMEOUT 10.6 s | PASS / PASS |
| `run/unsafe/oracle_ub_compiler_sites/no_typed_load_of_fresh_alloc.test` | TIMEOUT 10.2 s | PASS / PASS |

The machine ran out of commit memory during the gate (0.55 GB free at about 13:23, orchestrator).

## Files changed

- std/core/host.ax
- std/sys/windows/fs.ax
- std/sys/linux/process.ax
- std/sys/linux/fs.ax
- std/sys/windows/self_process.ax
- std/sys/linux/self_process.ax
- std/sys/windows/os.ax
- std/sys/linux/os.ax
- std/path/path.ax
- std/fs/fs.ax
- std/process/memory.ax
- compiler/interp/oracle.ax
- compiler/lir/builder.ax
- compiler/types/check/items.ax
- tests/std/host_services/host_fallback.py
- tests/std/host_services/host_fallback.test
- tests/std/host_services/host_services.py
- tests/std/host_services/host_services_linux.test
- tests/std/host_services/host_services_windows.test
- tests/std/host_services/oracle.ax.in
- tests/std/host_services/own_process_provider.ax
- tests/std/host_services/qa_host_fn_value.ax
- tests/std/host_services/qa_host_user_names.ax
- tests/std/host_services/services.ax.in
- tests/selfhost/bundle_common.py
- tests/selfhost/interp_opt/gen_interp_opt_tests.py
- tests/std/path/paths.ax.in
- tests/std/path/paths.py
- tests/std/path/paths_linux.test
- tests/std/path/paths_windows.test
- tests/std/fs_links/fs_links.py
- tests/std/fs_links/fs_provider.ax.in
- tests/perf/memory/baseline.json
- spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md
- _workspaces/reports/T651e-report.md

STATUS: COMPLETE round=1
