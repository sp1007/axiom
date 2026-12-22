# Fullrun-4 — Periodic Tier-1 Sweep (`non-selfhost`)

- **Commit:** `101541382e4ff9e498b4fa9fc21bf2f5b2f03630` (`10154138`)
- **Previous clean fullrun:** `3b705825` (`fullrun-3`, commit `096fe966`)
- **Mode:** `non-selfhost` (Tier 1: all non-selfhost tests + `selfhost/bundles_current.test`, 2,827 IDs)
- **Worktree:** `build-snap-fullrun-4/` (detached at `10154138`, clean)
- **Compiler:** `build-snap-fullrun-4/build/axiomc2.exe`
  - **Build:** `BUILD-AXIOMC OK` (Fixed-point O1 `sha256(axiomc2_O1) == sha256(axiomc3_O1)`, Stage0-guard OK on 6 smoke programs)
  - **Size:** `8659456` bytes
  - **SHA-256:** `221e7c1f40d2cdb0237765efbd9575998f83e0ba8012f4143a18339cefa9c3d5`
- **Baseline:** `_workspaces/baseline-failures.txt` (0 active entries)
- **Artifacts:**
  - ID list: `_workspaces/artifacts/fullrun-4-ids.txt` (2,827 IDs)
  - JSON results: `_workspaces/artifacts/fullrun-4.json`

## Summary Counts

- **Suite total:** `TOTAL 6128 PASS 6085 FAIL 7 SKIP 26 XFAIL 10` (`xpass=0`, `crash=0`, `timeout=0`, `weak_native=133`)
- **Failing IDs (outside baseline):** 5 IDs (7 failing mode results):
  1. `conformance/stress/f001.ax` (`interp`, `native`, `native-O1` — 3 fails)
  2. `conformance/stress/f002.ax` (`ui` — 1 fail)
  3. `link/dll/gnu_ld_run.test` (1 fail)
  4. `ui/backend_ice/sat_u128_emit_mc.test` (1 fail)
  5. `ui/method/inherent_methods_err.ax` (1 fail)
- **Cache summary:**
  - `CACHED 277 HITS 151 MISS 2027 UNCACHEABLE 649 STORED 1943 dep_source=exact`
  - `VERIFY-SAMPLE seed=1668493683 n=20 of 151 hits`
  - **`CACHE-MISMATCH`:** `0` (`mismatch: []`)
- **Timeouts:** `0` (no tests needed `--timeout-scale 6` re-run)
- **`archcheck.py`:** `archcheck: 232 files scanned, 0 violations` (exit 0)
- **`harness_check.py`:** `HARNESS OK` (exit 0; optional PreToolUse guard hook warning only)

## Regressions & Root-Cause Analysis

All 5 failing IDs were re-run fresh with `--no-cache -v` and reproduced identically (`TOTAL 7 PASS 0 FAIL 7`).

### 1. `conformance/stress/f001.ax` (3 modes: `interp`, `native`, `native-O1`) & `conformance/stress/f002.ax` (`ui`)

- **Suspected culprit commit:** `2d69ea8d` — **T498f** (`axiom-semantics`): *Fix — assignment through an index into an immutable `let` binding (`a[0] = 9`, `hs[0].n = 5`) is accepted*
- **Repro:**
  ```
  python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v conformance/stress/f001.ax conformance/stress/f002.ax
  ```
- **Observed output:**
  - `f001.ax` (`interp`, `native`, `native-O1`):
    ```
    error[AX_TYPE_ASSIGN_IMMUTABLE]: cannot assign twice to immutable variable
     --> tests/conformance/stress/f001.ax:6:22
      |
    6 |     let a = mut_view(p.x);
      |                      ^
    ```
  - `f002.ax` (`ui`):
    ```
    missing diagnostics: ERROR AX_CAP_CONFLICT_MUT at line 8 | unexpected diagnostics: ERROR AX_TYPE_ASSIGN_IMMUTABLE at line 8
    ```
- **Cause:** Both stress tests declare `let p = Point { x: 1, y: 2 };` (immutable) and then take `mut_view(p.x)`. T498f tightened mutability checking in `compiler/types/typeck.ax` so taking `mut_view` of a field of an immutable `let` binding now emits `AX_TYPE_ASSIGN_IMMUTABLE` (blocking `f001.ax` from compiling and shadowing `AX_CAP_CONFLICT_MUT` in `f002.ax`). Both tests need `let mut p = ...` if T498f's mutability rule is intended.

### 2. `link/dll/gnu_ld_run.test`

- **Suspected culprit commit:** `4f2daaf0` — **T423h** (`axiom-frontend`): *Driver — load std modules on demand from `use std.…` and add the host provider modules for native builds (ADR-0048; `__ax_host_exit` undefined)*
- **Repro:**
  ```
  python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe build/_tmp_gnu_ld .
  ```
- **Observed output:**
  ```
  ValidationError: 10/1076 GNU ld cross-linked tests failed:
    host/fs/clock.ax: undefined reference to `__ax_host_monotonic_ns'
    host/fs/dir.ax: undefined reference to `__ax_host_heap_alloc', `__ax_host_mkdir'
    host/fs/file_io.ax: undefined reference to `__ax_host_heap_alloc', `__ax_host_open'
    host/fs/metadata.ax: undefined reference to `__ax_host_heap_alloc'
    host/heap/provider_native.ax: undefined reference to `__ax_host_heap_alloc', `__ax_host_heap_realloc'
    host/io/args.ax: undefined reference to `__ax_host_args_count', `__ax_host_heap_alloc'
    host/io/env.ax: undefined reference to `__ax_host_heap_alloc'
    host/io/exit7.ax: undefined reference to `__ax_host_exit'
    host/io/invalid_handle.ax: undefined reference to `__ax_host_heap_alloc', `__ax_host_read'
    host/io/write_stdout_stderr.ax: undefined reference to `__ax_host_stdio'
  ```
- **Cause:** `gnu_ld_run_oracle.py` compiles every `tests/run/**/*.ax` via `inspect --emit=obj` and links with GNU `ld`. The 10 `tests/run/host/{fs,heap,io}/*.ax` tests call `__ax_host_*` symbols provided by the host provider modules added in T423h, which are not linked by `gnu_ld_run_oracle.py`'s `--emit=obj` + GNU `ld` path.

### 3. `ui/backend_ice/sat_u128_emit_mc.test`

- **Suspected culprit commit:** `2e50e70a` — **T498h** (`axiom-backend`): *Native — a large by-value aggregate argument is copied about four times on the stack; cut to the ABI minimum*
- **Repro:**
  ```
  build\axiomc2.exe inspect --emit=mc tests/ui/backend_ice/sat_u128_lowered.mir
  ```
- **Observed output:**
  - Expected substring: `48 03 45 80 48 13 55 88` (`add rax, [rbp-0x80]; adc rdx, [rbp-0x78]`)
  - Actual stdout contains: `48 03 45 90 48 13 55 98` (`add rax, [rbp-0x70]; adc rdx, [rbp-0x68]`)
- **Cause:** T498h reduced aggregate stack slots in `compiler/abi/win64.ax`, `compiler/lir/builder.ax`, and `compiler/target/x64/frame.ax`, shrinking the stack frame of `sat_u128_lowered.mir` by 16 bytes (`sub rsp, 0x90`). The `add`/`adc` encoding is still emitted correctly, only the hardcoded RBP displacement bytes shifted by `+0x10`.

### 4. `ui/method/inherent_methods_err.ax`

- **Suspected culprit commit:** `4579f0ec` — **T517** (`axiom-semantics`): *E13.4 — Safety profile enforcement (`@forbid_unsafe`, capability-only IO/net/fs, sandbox verification)*
- **Repro:**
  ```
  build\axiomc2.exe check tests/ui/method/inherent_methods_err.ax
  ```
- **Observed output:**
  ```
  error[AX_SEC_CAPABILITY_FORGERY]: safe capability view or authority token cannot be forged from raw pointers or integer addresses outside unsafe
   --> tests/ui/method/inherent_methods_err.ax:16:15
     |
  16 |     Point.sum(10); //~ ERROR AX_TYPE_MISMATCH
     |               ^^
  ```
- **Cause:** T517's capability forgery check intercepts passing an integer literal (`10`) where a `view<Point>` parameter is expected and emits `AX_SEC_CAPABILITY_FORGERY` instead of `AX_TYPE_MISMATCH`.

## Commit Range (`3b705825..10154138`)

Key commits between `fullrun-3` (`3b705825`) and `fullrun-4` (`10154138`):
- `10154138` T422d: native `.await` on generic `Future` impl
- `4579f0ec` T517: E13.4 safety profile enforcement (**suspected for `ui/method/inherent_methods_err.ax`**)
- `c8578839` T484: -O1 constant folding of bit intrinsics
- `d89e8b2a` T423d: method-level bound naming impl-level generic
- `2e50e70a` T498h: reduce large by-value aggregate stack copies (**suspected for `ui/backend_ice/sat_u128_emit_mc.test`**)
- `8b6039f1` T512: E13.3 profile checking
- `3b6026d3` T445a: by-value match/if-let/while-let pattern binding drop scope
- `4070d777` T499c / `c64480a9` T499b: unified exhaustiveness checker & tuple patterns
- `26da17f0` T423e: self entry placeholder rewrite keying
- `2dbbd763` T453b: `inspect --emit=mc` object-path encoder parity
- `49e3f942` T422e: `AsyncMutexGuard` across `.await`
- `f564f780` T423a: `drop_in_place<T>` glue-only types
- `6943c89e` T496b: `a..=` / `..=` parser error
- `4f2daaf0` T423h: on-demand std loading + host provider modules (**suspected for `link/dll/gnu_ld_run.test`**)
- `2d69ea8d` T498f: immutable binding index/field write & mut_view check (**suspected for `conformance/stress/f001.ax`, `conformance/stress/f002.ax`**)
- `67764a6d` T422c, `c43df21b` T498g, `f0832f48` T498e, `f4a693b3` T424, `0783fc0c` T448, `036ed0b1` T497a, `da0edcbb` T498c

FULLRUN_VERDICT: REGRESSIONS conformance/stress/f001.ax conformance/stress/f002.ax link/dll/gnu_ld_run.test ui/backend_ice/sat_u128_emit_mc.test ui/method/inherent_methods_err.ax
