# T575 — Fix T552 regression: Drop-typed static initializers rejected with AX_CTM_RESOURCE_ESCAPE

## Root cause
`lift_check_at` (`compiler/interp/interp.ax`, the SPEC-60 AXS-CTM-011 lifting barrier shared by
`interp_eval_const_expr_into` and `compiler/interp_opt/session.ax`) called `mir_type_needs_drop_in` on every struct /
enum / tuple / array **type** and returned "escape" when the type had drop glue, before the per-field / per-variant value
walk. Any `static` / `const` whose type (or a field type) has a user `impl Drop` was therefore rejected, even for plain
data (`static IMM_GUARD: Guard = Guard { id: 77i64 }`), which broke `run/static_items/basic_repros_and_counters.ax`,
`run/static_items/qa_nested_atomic_drop_opt.ax` and, through them, `link/dll/gnu_ld_run.test`.

## Fix (per arch-T575 decision: liftability is a property of the value)
- Removed the type-level drop-glue rejection. The structural walk decides: a heap owner (`Box`, `Vec`, `String`,
  `HashMap`, a user `impl Drop` holding one) is rejected exactly when the walk reaches a non-null comptime pointer; a
  `mut_view`, a view of a dead comptime local, closures / slices stay rejected as before. Payload enums walk only the
  active variant (fixes T552-qa N1: `B.Nothing` of `enum B { Owned(Box<u32>), Nothing }` lifts).
- Added `lift_is_resource_struct`: capability tokens and OS resource handles whose fields may be plain data (empty
  `String`, bools, an integer handle) are rejected by type identity — `std.*` structs named `FsCap`, `NetCap`, `EnvCap`,
  `ProcessCap`, `ClockCap`, `SandboxCaps`, `RootCaps`, `File`. Only types whose module path starts with `std` match, so a
  user type named `File` is ordinary data (tested). `Mutex` / `RwLock` / atomics are deliberately not listed: they are
  pure in-memory synchronisation state and `static` locks are a legitimate pattern (no OS handle).
- `mir_type_needs_drop_in` stays imported (still used by the interpreter elsewhere).

## Decisions taken (recorded, not asked)
1. **Empty `Vec` lifts.** `vec_new()` has a null buffer, so it is plain data under the value rule (as in Rust's
   `const V: Vec<u32> = Vec::new()`). `ui/comptime/qa_t552_escape_variants_err.ax` pinned `const VV: Vec<u32> = vecret()`
   (empty) as an escape; `vecret` now pushes one element, so the same line is still a genuine `AX_CTM_RESOURCE_ESCAPE`
   (a live comptime allocation). The empty case is covered positively (`static mut M_EMPTY` in the new run test).
2. **`ui/comptime/ctm_resource_escape_err.ax`** pinned `const O: Owner = make_owner()` (a plain-data `impl Drop` struct)
   as an escape — exactly the over-conservative rule this task removes. `Owner` now also holds a live `heap_alloc`
   buffer, so the same line remains a genuine escape; the header comment explains the T575 rule.
3. **Capability tokens cannot be built in comptime code** (`RootCaps.acquire()` inside a `comptime fn` is
   `AX_SEC_AMBIENT_AUTHORITY_FORBIDDEN`, T517; token fields are private), so the identity rule is defence in depth and is
   exercised by the negative test through `std.io.File` (pub fields, constructible), which the walk alone would accept.
4. Statics of non-`Share` types (`Box` / `Vec` holders, `enum B`) are written `static mut` in the tests:
   an immutable `static` of such a type is `AX_CONC_UNSYNC_STATIC` (pre-existing, T552-qa N2) and that typeck error
   suppresses const evaluation.

## Pre-existing behaviour observed (not changed; outside this task's paths)
- Two uses of a non-Copy `const` in one function body (`let a = C; let b = C;`) are rejected by the move checker as
  `AX_MOVE_USE_AFTER_MOVE`, and `view(C_NOTHING)` of a non-Copy const is `AX_CAP_OUTLIVES_OWNER`. SPEC-12 / arch-T575
  say each use materialises a fresh value; this is an ownership-checker issue independent of the lifting barrier (same
  behaviour before T552). The new run test uses the const once per call (two calls → two drops, observed). Suggested
  follow-up for the architect: treat a `const` path expression as a fresh rvalue in move / capability analysis.
- Assigning to a `static mut` of a `Drop` type does not run the old value's `Drop` (both interp and native). This is
  what `run/static_items/basic_repros_and_counters.ax` already pins (its single drop comes from a local guard); the new
  test pins the same and comments it.

## Tests
- `tests/run/comptime/t575_drop_typed_static_lift.ax` (new, interp / native / native-O1, exact stdout + exit 7):
  `static` and `static mut` of an `impl Drop` struct, a nested holder, an array of them, a `comptime fn`-built holder,
  owning enum lifted as `Nothing` (static and const), empty `Vec`, a user struct named `File`; const of a Drop type used
  in two calls (drop count 2 observed); static `Drop` never runs (ids ≥ 1000 print `STATIC DROPPED`, absent from the
  exact stdout).
- `tests/ui/comptime/t575_drop_typed_escape_err.ax` (new): `impl Drop` struct holding a live `Box`, `Vec` with an
  element, `B.Owned(box_new(1))` as `static mut` and as `const`, `std.io.File` handle — 5 × `AX_CTM_RESOURCE_ESCAPE` at
  exact lines; plain `impl Drop` struct and `B.Nothing` lift without diagnostics.
- Updated `ui/comptime/ctm_resource_escape_err.ax`, `ui/comptime/qa_t552_escape_variants_err.ax` (see decisions 1–2;
  every error line kept).

## Verification (snapshot build-snap-T575: HEAD 59d0a665 + this change)
- `python tools/build_axiomc.py --out build --root .`: STAGE1 OK, seeded STAGE2/STAGE3 OK, FIXED-POINT (O1) OK
  (axiomc2 == axiomc3, sha256 a75574943d389e81…), STAGE0-GUARD OK.
- `axtest --compiler build/axiomc2.exe -j 2 --no-cache comptime static_items link/dll/gnu_ld_run`:
  TOTAL 116 PASS 115 FAIL 0 SKIP 1 (the axiom0-internal `ui/comptime/static_err.ax`). Includes
  `run/static_items/basic_repros_and_counters.ax` and `run/static_items/qa_nested_atomic_drop_opt.ax` in
  `[interp]`, `[native]`, `[native-O1]` (unchanged files), `link/dll/gnu_ld_run.test`, every `qa_t552_*` and T552 test.
- `taskgate.py --task T575 -j 2`: TOTAL 1136 PASS 1135 FAIL 0 SKIP 1, BASELINE OK, archcheck 0 violations, smoke OK,
  WEAK-NATIVE 0 in the task's own tests; TASKGATE exit 0. 6 selfhost ids deferred to the periodic full run by the tool.
- Baseline: the three `regression:T552 T575` lines and their (now empty) comment block are removed.


## Round 1

QA finding F1 (MAJOR): the hand-written name list in `lift_is_resource_struct` (`FsCap` ... `RootCaps`, `File`) let forged
`AsyncFile`, `AsyncTcpListener`, `AsyncTcpStream`, `AsyncUdpSocket` lift (plain-data fields: integer handles, null
reactor pointer). Fixed by replacing the name list with a structural rule (`compiler/interp/interp.ax`,
`lift_is_resource_struct`). A struct defined in `std` (module path root `std`) is a comptime resource when:

- **(a)** its module is `std.security.cap`: every capability token (`FsCap`, `NetCap`, `EnvCap`, `ProcessCap`,
  `ClockCap`, `SandboxCaps`, `RootCaps`); none of these has an `impl Drop`.
- **(b)** it declares a field named `handle`, `raw_handle` or `os_handle`. This covers OS-handle carriers that have no
  `Drop`: `Reactor`, `IoOpSlot` (`std.asyn.reactor`), `ScopedJoinHandle`, `SpawnSlot`, `ScopeNode` (`std.thread`),
  `FiberSlot` (`std.fiber`).
- **(c)** it has its own `impl Drop` and its module is not a pure-memory owner module (`std.alloc.*`, `std.text.*`,
  `std.bytes.*`). Memory owners (`Box`, `Vec`, `String`, `ByteBuf`, `Arena`, allocator boxes) are still decided by
  the value walk: a live comptime allocation escapes, and an empty one lifts.

The rule fails closed. A new std type with `Drop` outside the memory modules is rejected automatically: nothing needs
editing, and the failure mode is a diagnostic, never a silent lift. User types are never matched. `Mutex`, `RwLock` and
atomics have no `Drop` and no handle field, so they keep lifting: a `static Mutex<u32>` is tested positively.
`HashMap` has no `Drop` of its own; its escape is decided by the walk over its `Vec` buffers.

**Audit of `std` (`impl Drop for` in std/**, plus handle-field structs), and the rule that covers each type:**

- Rule (c), files / sockets / async I/O: `File` (std.io); `AsyncFile`, `AsyncCloseFuture`, `AsyncFlushFuture`
  (std.fs.async_file); `BinaryWriter` (std.fs); `AsyncTcpListener`, `AsyncTcpStream`, `AsyncUdpSocket`,
  `TcpStreamShared`, `AcceptFuture`, `ConnectFuture`, `UdpRecvFromFuture`, `UdpSendToFuture` (std.net); `IoBuf`,
  `AsyncRead/WriteBuf/SliceFuture` (std.io.async_io).
- Rule (c), threads / fibers / async runtime: `JoinHandle`, `Scope`, `CancelSource`, `CancelToken` (std.thread);
  `Fiber`, `FiberScheduler` (std.fiber); `TaskHandle`, `LocalTaskHandle`, `TaskJoin` (std.async.task); `TaskGroup`,
  `GroupResults` (std.async.group); `CancellationSource`, `CancellationToken`, `CancelledFuture` (std.async.cancel);
  `ResourceGovernor`, `ResourceLease` (std.async.governor); `SleepFuture` (std.async.timer); `Waker`;
  `AsyncSender`/`AsyncReceiver`/`SendFuture`/`RecvFuture` (std.async.channel); `AsyncMutexGuard`,
  `AsyncMutexLockFuture`, `AsyncSemaphorePermit`, `AsyncSemaphoreAcquireFuture` (std.async.sync).
- Rule (c), sync / shared ownership: `Arc`, `Weak`, `Rc`, `RcWeak`, `OnceCell`, `MutexGuardImpl`,
  `RwLockRead/WriteGuardImpl`, `Sender`/`Receiver`/`UnboundedSender`/`UnboundedReceiver` (std.sync.*).
- Rule (c), security: `MappedRegion`, `TimerScope` (std.security.ioguard); `Secret`, `SecretBytes`
  (std.security.secret). The process-local `Vec` copy in std.process is also caught by rule (c).
- Rule (a): the capability tokens listed above.
- Rule (b): `Reactor`, `IoOpSlot`, `ScopedJoinHandle`, `SpawnSlot`, `ScopeNode`, `FiberSlot`.
- Decided by the value walk (std.alloc / std.text / std.bytes): `Box`, `Vec`, `VecI32`, `Arena`, `alloc_box` /
  `foreign` boxes, `String`, `ByteBuf`.

None of the types that rules (a)–(c) reject lifted at T552 (76e63d69), except the rule-(b) types without drop glue,
which the T552 type-level check accepted. A search for `static` / `const` items of those types in tests/, std/ and
compiler/ found only raw-pointer statics (`*mut WinFiberSlot`), which the rule does not affect. So nothing that worked
before T552 regresses.

**QA note N1 (an `impl Drop` struct holding a heap address as `usize` now lifts): decision, not fixed.** A `usize`
carries no provenance, and the barrier's value rule (AXS-CTM-011) only covers pointer-typed fields. The same hole already
existed for non-Drop structs at T552. Flagging integers that happen to equal a live comptime synthetic address would be
heuristic: a hash or counter could coincide with one and be rejected without a reason. Under the spec the
integer-to-address cast is the user's own `unsafe` responsibility. Recorded for the architect as a possible SPEC-60
clarification ("integers are always liftable; provenance through integers is not tracked").

**Tests (round 1):**
- `tests/ui/comptime/t575_drop_typed_escape_err.ax`: adds a rule-(b) case (forged `ScopedJoinHandle<u32>`,
  `AX_CTM_RESOURCE_ESCAPE`), a rule-(c) case (`std.thread.CancelToken` with a null pointer, `AX_CTM_RESOURCE_ESCAPE`),
  and a positive `static M_OK: Mutex<u32>`.
- QA's `tests/ui/comptime/qa_t575_resource_handles_err.ax` (`AsyncFile` and the three socket types, plus `File`
  nested in struct / array / tuple / enum / const) and `tests/ui/comptime/qa_t575_escape_adversarial_err.ax` are kept
  unchanged, and both pass.

**Verification (build-snap-T575, HEAD 59d0a665 + this change):**
- `build_axiomc.py --out build --root .`: STAGE1 OK, seeded STAGE2/3 OK, FIXED-POINT (O1) OK (axiomc2 == axiomc3,
  sha256 3cc80f8d21fa2ae0…), STAGE0-GUARD OK.
- `axtest -j 2 --no-cache comptime static_items link/dll/gnu_ld_run`: TOTAL 118 PASS 117 FAIL 0 SKIP 1
  (axiom0-internal `ui/comptime/static_err.ax`). This includes both `static_items` tests (unchanged) in interp / native
  / native-O1, `gnu_ld_run.test`, and every T552, T575 and QA T575 test.
- `taskgate.py --task T575 -j 2`: TOTAL 1144 PASS 1143 FAIL 0 SKIP 1, BASELINE OK, archcheck 0 violations, smoke OK,
  WEAK-NATIVE 0 in own tests; TASKGATE exit 0.

## Round 2

QA finding F2 (MAJOR): rule (b) of `lift_is_resource_struct` matched only the exact field names `handle`, `raw_handle`,
`os_handle`, so a forged `std.asyn.executor.WorkerData` (pub, all fields pub, OS thread HANDLE in `pub thread_handle: i64`,
no `Drop`) lifted silently (`ui/comptime/qa_t575_std_audit_err.ax` line 74).

**Fix** (`compiler/interp/interp.ax`): new helper `lift_is_handle_field_name`; rule (b) now matches a field whose name is
`handle` or ends with `_handle` (byte `_` directly before the 6-byte suffix). Names that merely contain the word
(`handle_id`, `handles`, `handlers`) and id fields (`id`) are not matched. The rule is still restricted to structs whose
module root is `std`; user types are never matched.

**Final rule** (a std struct is a comptime resource, `AX_CTM_RESOURCE_ESCAPE`, when any holds):
- (a) its module is `std.security.cap` (capability tokens);
- (b) it declares a field named `handle` or `*_handle` (OS handle carriers, with or without `Drop`);
- (c) it has its own `impl Drop` and its module is not `std.alloc.*` / `std.text.*` / `std.bytes.*`.
Everything else (user types, std memory owners, plain std data) is decided by the structural value walk.

**Re-audit of std** (scratch script parsing every `struct` in std/** and listing fields named `handle`, `*_handle`,
`*fd`, `*sock`/`socket`, `hwnd`, `hfile`, `hevent`, `hthread`, `hprocess`, `iocp`, `*token`, `*_h`):
- New rule vs old: the only std structs newly matched are `WorkerData` (the F2 gap), `AcceptFuture` and `ConnectFuture`
  (`reactor_handle`; both already rejected by rule (c), they have `Drop`). No other std struct changes classification.
- Remaining handle-like fields not matched by (b): `ComponentBox.epoch_token` (std.component.hot_reload; a generation
  counter, not an OS resource; its `ptr` is a raw pointer decided by the walk), `WinAioReactor.iocp` (private struct in
  `std.sys.windows.iocp`, not constructible from user code, and only reachable through raw pointers, which the walk
  rejects when non-null), `AioOverlapped.aux_socket` (private, already matched by its `os_handle`).
- OS calls that create handles (`CreateFileW`, `CreateIoCompletionPort`, `FindFirstFileW`, thread / fiber creation) store
  them in the structs above or in heap slots reached through pointers (`FindFirstFileW` writes into an allocated slot);
  no other carrier found. std enums carry no handles (unchanged from round 1).
- QA note N3 (plain ids stay data): `TimerHandle { id: usize }`, `TaskId`, `ThreadId`, `FiberId`, `IoOpId` have no field
  named `handle`/`*_handle` and no `Drop`, so they still lift (the rule looks at field names, never at type names such
  as `TimerHandle`). Grep of tests/, std/, compiler/ for `static` / `const` items of any newly matched type
  (`WorkerData`, `AcceptFuture`, `ConnectFuture`): only the QA negative test; std uses `WorkerData` only through
  `*mut WorkerData`. The affected-set taskgate run (below) covers every test referencing these modules.

**Verification (build-snap-T575, HEAD 59d0a665 + this change):**
- `build_axiomc.py --out build --root .`: SEED/STAGE2/STAGE3 OK, FIXED-POINT (O1) OK (axiomc2 == axiomc3, sha256
  487ff679f6053d45...), STAGE0-GUARD OK.
- `axtest --compiler build/axiomc2.exe -j 2 --no-cache comptime static_items link/dll/gnu_ld_run`: TOTAL 119 PASS 118 FAIL 1
  - the single FAIL is the axiom0-internal `ui/comptime/static_err.ax` (`requires: axiom0-internal`, skipped in rounds 0-1
  via `--exclude-requires`); `ui/comptime/qa_t575_std_audit_err.ax` now passes (all 9 lines incl. line 74), as do both
  `static_items` tests (unchanged), `gnu_ld_run.test`, every T552 / T575 / QA T575 test.
- `taskgate.py --task T575 --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`:
  TOTAL 1145 PASS 1144 FAIL 0 SKIP 1, BASELINE OK, archcheck clean (278 files, 0 violations), smoke-check OK,
  WEAK-NATIVE 0 in the task's own/changed tests (11 elsewhere in the run); TASKGATE exit 0. 6 selfhost ids deferred to
  the periodic full run by the tool.

## Files changed
- compiler/interp/interp.ax
- tests/run/comptime/t575_drop_typed_static_lift.ax
- tests/ui/comptime/t575_drop_typed_escape_err.ax
- tests/ui/comptime/ctm_resource_escape_err.ax
- tests/ui/comptime/qa_t552_escape_variants_err.ax
- tests/ui/comptime/qa_t575_resource_handles_err.ax
- tests/ui/comptime/qa_t575_escape_adversarial_err.ax
- tests/ui/comptime/qa_t575_std_audit_err.ax
- _workspaces/baseline-failures.txt
- _workspaces/reports/T575-report.md

STATUS: COMPLETE round=2
