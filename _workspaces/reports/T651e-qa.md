# T651e QA

## Round 0

Snapshot `build-snap-T651e`, compiler `build/axiomc2.exe` (not rebuilt by QA). Probes on Windows and in WSL
Ubuntu-26.04 (non-root), -O0 and -O1; scratch only.

### Probes (all pass unless listed under findings)
- `link_metadata` / `set_executable`: empty, missing, NUL, non-ASCII, trailing separators, links and dangling links,
  no permission, names of 300 to 70000 bytes. Error codes only, no crash, words past the two result slots untouched,
  results untouched on error. Interpreter gives the same answers; a forged or out-of-bounds pointer is
  `AX_UNSAFE_INTERP_UB`.
- `process_run_self`: exit 0, 1, 255, 256, 259, 70000 (Linux keeps the low 8 bits), signals 6, 9, 13, 15; arguments with
  spaces, quotes, trailing backslashes, Vietnamese, emoji, newline, empty, 30000 bytes, arrive unchanged; 1.8 MB
  environment; stdin closed; bad names give -4; too large on Linux gives -9. 300 calls in a row: handle count (72) and
  fd count (3) stable, no zombie. The parent's environment is unchanged afterwards.
- `read_dir` on Linux: names with `\` and `:` give paths that open, also with a trailing `/` on the argument.
- Provider routing: alias, function value, function argument and qualified calls reach `__ax_host_X`; a Linux object
  without a provider has an undefined `__ax_host_*` (link error), never the Windows default. `extern` functions with the
  same names keep their symbol. User functions with the five names stay ordinary.
- Wrong signature: `AX_TYPE_UNKNOWN_INTRINSIC`. `os_kind` in comptime: `AX_CTM_CAPABILITY_DENIED`.
- `tests/std/fs_links` diff: the old cases are kept, one added. Not weaker.

### Not done by QA
- An own adversarial `remove_dir_all` probe on link trees was refused by the auto mode classifier (destructive action)
  and was not retried. Item 3 for `remove_dir_all` rests on the diff review and on `tests/std/fs_links` in the gate.

### Follow-ups (not must-fix)
1. A program that defines its own provider for any function of `std.sys.windows.process` (`args_count`, `arg`,
   `env_get`, `exe_path`, `exit`) and uses `std.path` or `std.fs` no longer links: undefined `__ax_host_os_kind`
   (the whole provider module is skipped, `pipeline.ax` `pipe_add_host_providers`). It built with the HEAD std. Loud,
   work-around: define `__ax_host_os_kind` too.
2. Linux `process_run_self`: `out[2]` includes the parent's resident size at the fork (child that does nothing, parent
   holding 300 MB: 300 MB). The contract in `host.ax` says "its peak resident bytes". Matters for the memory report of
   T651f.
3. Linux `process_run_self` in a program started with SIGCHLD ignored: returns -9 ("could not start") although the
   child ran to its end.
4. Pre-existing: a user environment variable `AX_FT` (any text) makes a Windows program fail with 0xC0000005
   (`std.sys.windows.io` reads it as an address).
5. Report wording: a `comptime` call of a `std.path` function fails at HEAD too (`AX_CONST_OVERFLOW`), so "before,
   std.path could run there" is not so.

### QA tests added
Both give the expected output at -O0 and -O1; through axtest (--no-cache -j 2): TOTAL 5 PASS 5, WEAK-NATIVE 0. A mutated provider value changes the output. `modes: native` for the first: the interpreter does not call a program's providers.

## Files changed
- tests/std/host_services/qa_host_fn_value.ax
- tests/std/host_services/qa_host_user_names.ax

### Gate (implementer's run, `build-snap-T651e/t651e-gate.log`, ended 14:49)
exit 1. `TOTAL 3769 PASS 3759 FAIL 6 SKIP 4 XFAIL 0`; archcheck clean (286 files, 0 violations); WEAK-NATIVE 29 in the
run, 0 in the task's own or changed tests; cache 0 hits, mismatch none. No JSON.

### Finding M1 (MUST FIX): `MEMGATE FAIL b2_json_fmt_O1`
Gate: arenas 14314922 > 13644037 x 1.02 (+4.92 %), heap_peak 26295057 > 25755543 x 1.02 (+2.09 %).
`examples/json_fmt` -O1 `--mem-report`, same compiler binary, only `std` differs:

| std | arenas | heap_peak |
|---|---|---|
| limit | 13916917 | 26270653 |
| HEAD | 13913567 | 25965902 |
| T651e | 14320953 | 26295089 |
| T651e without `process_memory` and `process_run_self` in `std/sys/windows/process.ax` | 13969575 | 25966330 |

The task's `std` growth causes it. Moving the two process services out (decided: no baseline raise) is NOT enough
alone: arenas stays 52658 bytes over. HEAD has 3350 bytes of room, so the rest of the task's `std` change (at least
53 KB of arenas) also has to go, or the decision about the baseline has to be taken again. The last row is an estimate
of the split: scratch copy, provider code and its kernel32 declarations removed, nothing added.

### The six failing ids
Repeats at 14:55-15:08, one at a time, `--no-cache -j 1 --timeout-scale 6`, at least 3.6 GB of free commit, compiler
`build-snap-T651e/build/axiomc2.exe` for both sides. T651e = the snapshot; HEAD = `git archive HEAD` in scratch
(HEAD sources and std, but not a HEAD-built compiler).

| id | gate | T651e | HEAD |
|---|---|---|---|
| run/unsafe/.../no_typed_load_of_fresh_alloc.test | TIMEOUT 10.2 s | PASS; script alone 0.4-0.5 s | PASS; 0.4-0.7 s |
| conformance/p13/.../ui_forbid_unsafe_and_policy_conflict.ax | TIMEOUT 10.1 s | PASS; `check` 0.1 s | PASS; 0.1 s |
| driver/dep_file/qa_cache_e2e_rtcreate.test | TIMEOUT 10.6 s | PASS; script alone 2.7-2.9 s | PASS; 2.6-6.6 s |
| conformance/p20/.../e20_4_hermetic_supply_chain_oracle.test | FAIL, probe --interp 0xC0000005 | PASS | PASS |
| run/opt_alias/opt_alias_engine.test | FAIL, probe build, empty output | PASS | PASS |
| run/opt_escape/opt_escape_engine.test | FAIL, probe build, empty output | PASS | PASS |

None reproduces, so none is attributed to the change. The three short ones are well inside their 10 s limit when the
machine is not loaded. For the other three the gate log shows only an access violation or an empty error output; the
memory shortage at 13:23 as their cause comes from the orchestrator, the log has no times to confirm it.

### Verdict reasons
The gate is failed by M1 alone. The fix changes `std`, so round 1 needs a new gate (and memgate) on the new change set.
The QA tests above are in the main tree, not in the snapshot.

VERDICT: FAIL round=0

## Round 1

Snapshot `build-snap-T651e` (HEAD ca77c4d8 plus the task, not refreshed), compiler `build/axiomc2.exe` sha256
c66828b8..., not rebuilt. All snapshot files of the change set are equal to the main tree's.

### 1. The split
- `os_kind` is in `std/sys/{windows,linux}/os.ax`; the two services are in `self_process.ax`.
- With an unresolved name planted in a copy of `windows/self_process.ax`: a program using `std.process.args` and
  `std.path` builds and runs at -O0/-O1 (module not loaded); the control using `std.process.memory` reports the planted
  error.
- Own provider of each of `args_count`, `arg`, `env_get`, `exe_path`, `exit` with `std.path` and `std.fs.is_file`: builds
  and prints the expected line at -O0/-O1 on Windows (same as with HEAD std) and on Linux (COFF object linked and run in
  WSL). Round-0 follow-up 1 is fixed.
- Own `os_kind`, own `process_memory`, own `process_run_self`, both: the program's function is used.
- Follow-up 6: one own service plus a use of the other one from std is `AX_LINK_UNDEFINED_SYMBOL` (the whole
  `self_process` module is left out). Also an own `process_run_self` with `std.process.memory`. Loud; new functions only.

### 2. Baseline
- `baseline.json`: only `b2_json_fmt_O1.arenas_bytes` changed (13644037 -> 13979856), plus its `raised` record. The
  heap_peak and rss raises that the tool proposed are not in the file.
- `memgate.py --corpus small` run by QA: `MEMGATE PASS (5 workload(s))`; b2 arenas 13979856 exactly, heap_peak
  26031920 (+1.1 %, 0.9 % of room left), rss 39.0 MB.
- The ADR-0064 amendment says why, how much, that it is temporary and that T799b takes it back. T799b's file has the
  target of at most 13644037 among its acceptance items.

### 3. Lists
The only generators that list `std/sys/windows` files are `tests/selfhost/bundle_common.py` and
`interp_opt/gen_interp_opt_tests.py`; both have `os.ax`. No generated selfhost bundle calls `os_kind` without a
definition of `__ax_host_os_kind` (the 7 without one only declare it, from `host.ax`). No list of Linux providers or
package manifest needs the new files: a program names Linux providers with `use`.

### 4. Evidence
- `t651e-build-r1.log`: `FIXED-POINT (O1) OK` c66828b8..., `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`; the binary on disk has
  that hash.
- `t651e-r1-ids.log`: TOTAL 158 PASS 158 FAIL 0, WEAK-NATIVE 0. The log prints no ids; its 20 + 84 units agree with
  the 104 lines of the implementer's `r1_ids.txt`. `t651e-own.log`: 16/16.
- The 104 ids were not complete for the delta: `run/linux_sys` (the Linux providers changed), the freestanding, link
  and encode tests that name the providers, and most selfhost bundle tests (the two list edits change the bundles) are
  not in it. QA ran `run/linux_sys`, `std/freestanding_core`, `ui/freestanding`, `link/elf_image`,
  `gnu_as_vectors.ax`, `std/host_services`, `std/path`, `std/fs_links` (`--no-cache -j 2`): TOTAL 77 PASS 77,
  WEAK-NATIVE 0; and `selfhost/kernel/qa_kernel_arena.ax`, `selfhost/source/qa_source_span.ax`: TOTAL 6 PASS 6. The
  other selfhost bundle tests were not run again; they rest on the static check of item 3, the fixed point and
  `bundles_current`. The periodic full run covers them.
- Round-0 results: 7791b60..ca77c4d8 differs in `compiler/` only in `driver/pipeline.ax` (T558k) and
  `types/check/unsafe_check.ax` (T799e), and not in `std/`. With the limit above, the argument that they stay valid holds.

### 5. Tests and change list
- The two QA tests and `own_process_provider.ax` are in the snapshot and pass (in the 77).
- NOT MET at present: `taskctl.py changes T651e` prints `REFUSED entry 'compiler/lir/builder.ax' lies inside the paths
  of running task T651b` (T651b was started with `--force`). This is board state, not a defect of the change: the main
  tree's diff of that file is exactly T651e's five lines. Before accept, take the file out of T651b's paths until T651e
  is accepted, and run `changes` again. Do not pass it with `--allow-unlisted`: the commit would lack `builder.ax`.

No must-fix finding in the change itself. Follow-ups 2 to 6 stay open (1 is fixed).

VERDICT: PASS round=1
