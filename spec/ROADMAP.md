# Axiom implementation roadmap (P0 → v1.0 → ecosystem)

## Tóm tắt
Lộ trình ràng buộc của toàn dự án. P0–P10: viết compiler `axiom0` bằng C11 chỉ đủ để biên dịch
được bản viết lại bằng Axiom (`axiomc`) và đạt điểm cố định (T087); sau đó axiom0 đóng băng, mọi
tính năng P11–P23 viết một lần bằng Axiom; P24 (hệ sinh thái) hoãn tới khi chủ dự án quyết định.
Chín nguyên tắc R1–R9: spec rộng – cài đặt theo lát cắt dọc; lõi trước, tự biên dịch, rồi mới mở
rộng; lập kế hoạch cuốn chiếu trong khung cố định (task lập kế hoạch T2NN, gate T3NN); mọi yêu cầu
đều được truy vết; Windows x64 trước; C tối thiểu; thư viện chuẩn viết bằng Axiom ngay từ đầu; gate
chỉ có ĐẠT hoặc BỊ CHẶN. Đợt thẩm định 2026-09-30 đã chỉnh: test viết trước bản native mang dấu
`native-after`; oracle chạy được heap/hệ điều hành qua intrinsic "host"; tách các task quá lớn;
file dùng chung tách theo vùng. Thay đổi phạm vi phải có ADR và một dòng trong nhật ký cuối file.

Status: **baseline, binding**. Owner: axiom-architect. Changing a phase, an epic's scope or the phase
dependency graph requires an ADR (`spec/decisions/`) and an entry in the change log at the bottom.
Task-level detail lives on the board (`_workspaces/tasks/`); this file fixes the *shape* of the whole
project so tasks created at different times stay consistent.

Normative sources: `docs/base/specs`, `docs/base/tasks`, `docs/base/others` (concluded, lightly
reviewed). `docs/base/discussions` is brainstorming only. Numbers below are docs/base file numbers.

## 1. Roadmap decisions

- **R1 — Spec goes wide, implementation goes vertical** (0263 §52, 0152 §81). Every feature crosses
  the whole pipeline with tests before the next starts.
- **R2 — Core first, then self-host, then breadth.** P0–P10 build the Stage-0 compiler `axiom0` (C11)
  far enough to compile its own Axiom rewrite `axiomc`, reaching a fixed point (T087). This follows
  the later ladder (0263 §51, tasks/0260, tasks/0262) rather than the earlier order in 0152 §80, which
  put async/concurrency/GPU before self-hosting: doing that would implement every such feature twice
  (in C, then again in Axiom).
- **R3 — axiom0 freezes at the self-host gate.** After T087, `bootstrap/axiom0` receives only bug
  fixes needed to rebuild `axiomc` from scratch (bootstrap trust chain). All phases P11+ are
  implemented in `compiler/` (Axiom source) and `std/`, built by `axiomc`. Engineers keep their
  areas (frontend/semantics/backend/stdlib); only the implementation language changes.
- **R4 — Rolling-wave planning with a fixed frame.** Phases P0–P10 are fully tasked now. Each phase
  P11+ has a fixed **planning task** (T2NN) and **gate task** (T3NN) already on the board. The planning
  task expands only the epics listed here into tasks, following §4. New scope discovered later becomes a
  new epic through an ADR — never ad-hoc tasks.
- **R5 — Every requirement is traced.** `spec/requirements/CATALOG.md` maps each requirement to a task
  or to an epic here (`EPIC(E15.3)`); the phase planning task converts its epics' requirements to task
  ids. `reqcov.py --strict` must pass at every gate.
- **R6 — Targets:** Windows x64 PE first, Linux x64 ELF second (0181) — Linux arrives after
  self-hosting (E16.9, by R7); other targets in P16 through the shared target-independent LIR /
  target description (0152 §68, 0163).
- **R7 — Minimal C, general core.** The C core exists only to reach self-hosting fast; C code that
  will be rewritten anyway is waste. axiom0 implements exactly the self-host subset defined in
  `spec/SPEC-00-bootstrap.md` (T003a) — nothing more — while its data models (types, HIR, MIR, LIR,
  target description, object model) reserve extension points for every later epic
  (`spec/SPEC-04-core-extensibility.md`), so P11+ features plug in without redesign. Features not
  needed to compile axiomc (dyn/vtables, comptime fn, linear-scan regalloc, optimizer ladder 2,
  Linux ELF, separate compilation, unwind info…) are post-T087 epics. QA fails any axiom0 change
  that implements out-of-subset features.
  *Conditional exception (ADR-0005 §7):* if the stage-1 gate T086 measures a self-compile outside the
  SPEC-20 budget, the architect pulls a minimal linear-scan slice of E15.8 into axiom0 as a new P10
  task before T087. Nothing else may be pulled forward without an ADR.
- **R8 — Std in Axiom as soon as possible.** The standard library (including the self-host std subset)
  is written in Axiom from the start and compiled by axiom0 — never implemented in C; C provides only
  compiler intrinsics (including the host-interface intrinsics of ADR-0002, which the oracle implements
  so std also runs under the MIR interpreter) and FFI to the OS. Each std task depends on exactly the
  language features it uses — in the oracle **and** natively — so library work (and dogfooding of the
  compiler) starts as early as possible but never before a feature it needs. std is not ported at
  self-hosting: axiomc compiles the same sources.
- **R9 — Gates are PASS or BLOCKED** (0264 §20, ADR-0005 §3). A gate never closes with a known
  implementation bug; the only tolerated non-passing tests are `xfail` entries for a spec gap that has
  an ADR and a task. Tests written before their native support carry `native-after: <task>`, removed
  by that native catch-up task (ADR-0005 §1).

## 2. Phase map

```
P0 foundation+traceability → P1 kernel → P2 frontend → P3 semantic core (oracle)
  → P4 first native exe → P5 language core → P6 ownership/capability/drop
  → P7 abstraction (methods, generics, traits, closures, const items, raw pointers, host interface;
       modules T060 open right after the P5 gate, in parallel with P6)
  → P8 FFI (the rest of backend maturity moved after self-hosting by R7)
  → P9 core+std libraries → P10 self-hosting fixed point (axiom0 frozen)
        ├─ P11 concurrency & async ───────────────┐
        ├─ P15 optimizer 2.0 + regalloc (opens at once; vectorization waits for P12)
        ├─ P12 numeric, float, SIMD
        ├─ P13 low-level, unsafe, freestanding, security ── P16 targets ── P17 debugging
        ├─ P14 comptime 2.0, reflection, generators
        └─ P18 compiler architecture 2.0 ── P19 developer tooling
                                           └─ P20 build & packages (also needs P16)
  P21 std completion (needs P11, P13)   P22 GPU & heterogeneous (needs P11, P12, P16)
  P23 v1.0 conformance, freeze, release (needs P11–P22)
  P24 ecosystem runtimes (post-v1, deferred until the owner decides)
```

| Phase | Tasks now | Planning task | Gate task | Depends on gates |
|---|---|---|---|---|
| P0 foundation / traceability | T001–T006, T003a, T092–T111 | — | T111 | — |
| P1 kernel | T007–T009 | — | (T022) | P0 foundation tasks they name (run alongside traceability) |
| P2 frontend | T010–T016, T015b | — | (T022) | P1 |
| P3 semantic core | T017–T022 | — | T022 | P2, P0 gate T111, ownership spec T045 (for T018) |
| P4 native | T023–T029, T025b | — | T029 | P3 |
| P5 language core | T030–T044, T038b | — | T044 | P4 |
| P6 ownership | T045–T052, T048b (spec T045 runs early) | — | T052 | P5 |
| P7 abstraction | T053–T057, T054b, T059–T062, T061a–T061d (T060 opens after the P5 gate) | — | T062 | P6 |
| P8 FFI (backend maturity trimmed by R7) | T065 | — | (T075) | T060, T061b |
| P9 libraries (self-host std subset) | T069–T075, T071b, T071c, T073a, T074b | — | T075 | P7, P8 |
| P10 self-hosting | T076–T087 | — | T087 | P9 |
| P11 concurrency & async | T088–T090, T400–T428 | T211 | T311 | P10 |
| P12 numeric & SIMD | T450–T480 | T212 | T312 | P10 |
| P13 low-level & security | T500–T535 | T213 | T313 | P10 |
| P14 language completion: comptime 2.0, reflection, generators, dyn | T058, T550–T574 | T214 | T314 | P10 |
| P15 optimizer 2.0 + regalloc | T063, T064, T600–T629 | T215 | T315 | P10 (E15.5 needs P12) |
| P16 targets & platforms | T066, T650–T699, T664a, T668a, T675a, T699a–T699k (E16.14, not gated) | T216 | T316 | P13 |
| P17 debugging & introspection | T068, T700–T734 | T217 | T317 | P16 |
| P18 compiler architecture 2.0 + Windows artifact kinds | T067, T750–T776 | T218 | T318 | P10 |
| P19 developer tooling | T800–T819 | T219 | T319 | P18 |
| P20 build & packages | T850–T881 | T220 | T320 | P16, P18 |
| P21 std completion | T900–T949 | T221 | T321 | P11, P13 |
| P22 GPU & heterogeneous | T950–T992 | T222 | T322 | P11, P12, P16, E21.6 |
| P23 v1.0 release | T091, T1000–T1010 | T223 | T323 | P11–P22 |
| P24 ecosystem (post-v1) | — | T224 (deferred) | T324 (deferred) | P23 + owner decision |

Core vertical-slice names (ADR-0005; SPEC-00 holds the full BOOT-00..38 map): VS0 = T022 (oracle),
VS1 = T029 (first native, 0263 §51 VS#1), P5 gate = T044, VS2 = T086–T087 (self-hosting, 0263 §51
VS#2). Only board-editing tasks (T110, T111, T2NN) are "critical, run alone"; the P0 spec tasks and
the repository skeleton run in parallel (ADR-0005 §11).

## 3. Epics per phase (P11+)

Each epic: scope, key sources, exit criterion. Sources are starting points — the planning task also
pulls every catalogue requirement marked `EPIC(<id>)`.

### P11 — Concurrency & async (compiler/ + std/)
- **E11.1 Concurrency semantics** — Send/Share auto-traits, spawn capture rules, data-race = compile
  error, memory model. Src 0079 0091 0105 0033 0040 tasks/0298 tasks/0488 tasks/0685. Exit: race
  conformance suite green. *(T089, T400–T404)*
- **E11.2 Atomics & memory ordering** — Atomic<T>, orderings, fences, lowering to x64/other targets,
  oracle scheduler exploration. Src 0092 0208 tasks/0328 tasks/0515. Exit: litmus tests pass under
  oracle and native stress. *(T405–T409, T429)*
- **E11.3 Threads & synchronisation library** — thread spawn/join, Mutex, RwLock, Condvar, Once,
  channels, thread-local storage. Src 0203 0206 0207 0209 tasks/0329 tasks/0623. Exit: native stress
  suite. *(T090, T410–T414)*
- **E11.4 Async/await** — Future lang item, state-machine lowering, cancellation & drop, Waker.
  Src 0093 0201 0202 0248 tasks/0275 tasks/0297. Exit: async conformance. *(T088, T415–T419)*
- **E11.5 Executors, fibers & structured concurrency** — single/multi-thread executor, task groups,
  fiber/stackful model, scheduler. Src 0204 0205 tasks/0277 tasks/0278 tasks/0620. Exit: executor
  benchmarks + structured-cancellation tests. *(T420–T424)*
- **E11.6 Async IO integration** — IOCP (Windows), epoll/io_uring (Linux) reactor, unified IO model.
  Src 0221 tasks/0335. Exit: async file/socket tests. *(T425–T428)*

### P12 — Numeric, floating point & SIMD
- **E12.1 Integer model completion** — all widths incl. i128/u128 if specified, wrapping/checked/
  saturating families, bit ops, conversions. Src tasks/0327 tasks/0334 tasks/0431. *(T450–T455)*
- **E12.2 Floating-point semantics** — f32/f64 types enter the language here (axiom0 has none; T034),
  SSE2 scalar codegen and XMM argument passing in the Windows x64 ABI, IEEE-754 rules, NaN/signed zero, rounding, float formatting/
  parsing, math library accuracy contract, plus IEEE-754 f16 scalar in promotion lattice I < f16 < f32 < f64 lowered via F16C/SSE2 and opaque bf16 storage/conversion + SIMD dot-product type (without scalar + - * /). Src tasks/0338 tasks/0345 tasks/0331, ADR-0039. *(T456–T462, T480)*
- **E12.3 SIMD & vector types** — portable vector types, masks, lane ops, target feature detection.
  Src 0095 tasks/0337 tasks/0341 tasks/0344 tasks/0347. *(T463–T468)*
- **E12.5 CPU feature detection & function multiversioning** — explicit `@target_feature` /
  multiversioned functions with a generated dispatcher; features never change language semantics.
  Src tasks/0453 §194.14-15, 0095 §8, tasks/0341 (ASIMD-14). *(T475–T479)*
- **E12.4 SIMD backend** — SSE2/AVX2 (and NEON in P16) instruction selection/encoding for vector ops. *(T473b QA follow-ups T472a, T473d, ADR-0060; T472a follow-ups T472b, T472c)*
  Src tasks/0403 tasks/0407. *(T469–T474)*
- **E12.6 Engineering hygiene (cross-cutting, ADR-0054)** — public CI (GitHub Actions hosted subset, release
  archive), selfhost bundles as build products, `compiler/README.md` module map, monolith splits of `typeck.ax`,
  `mir/builder.ax`, `interp/interp.ax`, `driver/pipeline.ax`, real `examples/`. Not part of the P12 exit; T312 does not
  depend on it. *(T499f, T499g, T499n, T499o, T499h–T499m; Linux/qemu CI jobs T066a, T680a in P16)*
Exit (phase): numeric conformance + differential interp/native for float and vector programs.

### P13 — Low-level systems, unsafe, freestanding, security
- **E13.1 Unsafe & UB model** — builds on the minimal core version (T061a: raw pointers, unsafe blocks,
  memory intrinsics); here: full unsafe blocks/fns rules, raw pointer rules, provenance, trusted-unsafe
  boundaries, canonical unsafe asm(...) syntax, clobber verification & x86-64 inline assembly codegen. Src 0071 0044 tasks/0339 tasks/0282, ADR-0039. *(T500–T505, T534)*
- **E13.2 Raw memory, volatile, MMIO, layout control** — volatile, packed/aligned repr, unions (0072),
  address spaces, deterministic zero-initialization of all alignment padding bytes in @repr(C)/@repr(packed) struct constructors (ASLR infoleak defense). Src tasks/0328 tasks/0515 0067 0072, ADR-0039. *(T506–T510, T535)*
- **E13.3 Runtime composition & freestanding profile** — hosted vs freestanding, `@entry`, optional
  runtime, startup/static init/global state, runtime capability graph. Src 0143 0097 tasks/0358
  tasks/0359 tasks/0370 tasks/0455. *(T511–T515; T514 follow-ups T514a–T514e, ADR-0058; T514d QA follow-ups T514f–T514i, ADR-0059; T514a/T514b follow-ups T514j–T514k, ADR-0060; T514f QA follow-up T514l, ADR-0059 A3)*
- **E13.4 Safety profiles & capability security** — profiles, sandboxing hooks, secure memory,
  constant-time annotations, --hardened binary exploit shield on x86-64 (Intel CET ENDBR64 + PE GuardFlags, 32-bit KCFI signature check --cfi=type-hash, --stack-protector=strong canaries, 4 KiB stack-clash guard probing, std.security.spectre_index). Src tasks/0342 tasks/0449 tasks/0467 tasks/0703, ADR-0039. *(T516–T520, T535)*
- **E13.6 Fixed-address declarations (`@at`)** — owner requirements REQ-OWNER-003, REQ-OWNER-008,
  ADR-0001: overlay/placement of statics, arrays, structs, functions at absolute addresses, used
  with ordinary syntax; taking addresses of functions and variables (`address_of` / `address_of_mut`
  / `addr_of` -> `usize` and `fn as usize` casts) to inspect, verify, and bind `@at` items;
  `Volatile`/`Mmio` field types; overlap/alignment checks; absolute symbols and pinned sections in
  object writers and linker; raw-binary/ELF freestanding images; oracle simulated address space.
  Src ADR-0001, 0071 §31-32, 0044, 0097, tasks/0328.
  Exit: a freestanding test image with an `@at` vector table and UART register block runs under the
  oracle with a device model, and native images place every `@at` object at its address (verified via
  `addr_of` / `address_of`). *(T525–T529)*
- **E13.7 Module-relative bindings** — owner requirement REQ-OWNER-005,
  ADR-0001 §5-6: `@at(image("mod") + off)` / `image_self()` overlays resolved at module init in the
  hosted profile, hooked into the DLL/EXE initialisers of E18.7 (PE DLL output).
  Src ADR-0001, 0187, 0104, tasks/0336. Exit: a test DLL loaded into a test host EXE calls host
  functions and reads host data through module-relative bindings; missing module → DllMain FALSE. *(T530–T533)*
- **E13.5 Panic & unwinding strategy** — panic=abort vs unwind decision per profile, cleanup
  guarantees across unwinding. Src 0229 tasks/0351 tasks/0700. *(T521–T524)*
Exit: freestanding program boots without std; UB/safety conformance suite.

### P14 — Language completion: comptime 2.0, reflection, generators, dyn
- **E14.1 Comptime completion** — full comptime execution model, partial evaluation, specialization,
  sandboxed compile-time asset embedding (@embed_bytes, @embed_str) with package-root containment, QueryDb BLAKE3 invalidation, UTF-8 verification, and 64 MiB cap. Src 0102 0140 tasks/0340 tasks/0346 tasks/0509, ADR-0039. *(T550–T555, T573)*
- **E14.2 Reflection & derive** — compile-time reflection API, derive framework, code generation
  boundary (no textual macros unless specified). Src tasks/0343 tasks/0296 tasks/0433. *(T556–T560)*
- **E14.3 Generators & `yield`** — iterator state machines, lazy control flow, async generators (async gen fn -> AsyncIterator) with unified coroutine MIR state machine (no view/mut_view across suspension) and composite cancellation drop glue. Src tasks/0512, ADR-0039. *(T561–T565, T574)*
- **E14.4 dyn Trait & vtables** — dyn compatibility, coercion, vtable layout, native emission in read-only .rdata [__ax_vtables_start, __ax_vtables_end) with 32-bit trait_id_hash CFI check on dispatch. Src tasks/0476 217.49-50, 0212, ADR-0039. *(T058, T566–T569)*
- **E14.5 Surface ergonomics deferred by R7** — index auto-deref through `view`/`mut_view`
  (SPEC-03 AXS-SEM-047, ADR-0036 §4), axiomc only; plus any later R7-deferred surface conveniences.
  Src ADR-0036, T141 QA N3. *(T570–T572)*
Exit: derive(Debug/Eq/Hash/Serialize-style) implemented via reflection in std; generator tests.

### P15 — Optimizer 2.0
- **E15.1 OptIR: SSA / MemorySSA** — Src tasks/0398 0315 tasks/0366. *(T600–T604)*
- **E15.2 Alias & escape analysis, allocation promotion** — Src tasks/0395 tasks/0397. *(T605–T608)*
- **E15.3 Loops & bounds-check elimination** — SCEV, LICM, unrolling, BCE. Src tasks/0402. *(T609–T612)*
- **E15.4 Inlining, specialization, devirtualization** (+ copy propagation, SROA) — Src tasks/0401
  tasks/0551. *(T064, T613–T615)*
- **E15.5 Auto-vectorization** — Src tasks/0403 tasks/0407 0095. *(T616–T619)*
- **E15.6 LTO / whole-program / section GC / PGO** — Src tasks/0355 tasks/0408 tasks/0409 tasks/0410. *(T620–T623)*
- **E15.8 Register allocation (linear scan) & better instruction selection** — first P15 task so
  axiomc itself becomes fast. Src 0182 0235 0252 tasks/0557. *(T063, T627–T629)*
- **E15.7 Performance contract** — benchmark suite, code-size & compile-time budgets, regression CI.
  Src tasks/0706 0074. *(T624–T626)*
Exit: differential green at -O2; benchmark targets met and tracked in CI.

### P16 — Targets & platforms
- **E16.9 Linux x86-64 static** — SysV ABI, ELF64 writer, static linker, WSL test runs. Src 0192
  0053. *(T650, T066, T651, T652; first P16 tasks; CI job T066a, ADR-0054)*
- **E16.1 Target description as data** — TargetDesc/ISA tables, backend conformance. Src 0163
  tasks/0524 tasks/0784. *(T653–T656)*
- **E16.2 Linux ELF dynamic** — PIE, GOT/PLT, shared objects, libc interop. Src 0197. *(T657–T660)*
- **E16.3 AArch64 Linux** — Src 0193 tasks/0521, ADR-0039. *(T661–T664, T664a)*
- **E16.4 macOS AArch64 + Mach-O** — Src 0196, ADR-0039. *(T665–T668, T668a)*
- **E16.5 Android AArch64 (+JNI layer)** — Src 0198 0200. *(T669–T672)*
- **E16.6 WASM32** — Src tasks/0784, ADR-0039. *(T673–T676, T675a)*
- **E16.7 RISC-V64** — Src 0152 §59 tasks/0784. *(T677–T680; qemu-user CI jobs for aarch64 + riscv64 T680a, ADR-0054)*
- **E16.8 Cross-compilation & target matrix, OS platform layer** — any host builds for any target
  from one frontend; target SDK/sysroot selection. Src tasks/0453 tasks/0587 0220 tasks/0336. *(T681–T684)*
- **E16.10 Artifact kinds & library matrix** — for every tier-1 target: executables, **static
  libraries** (produce Axiom `.lib`/`.a`; consume C/system archives), **dynamic libraries** (produce
  PE DLL + import `.lib` / ELF `.so` / Mach-O `.dylib`; consume system and third-party dynamic libs,
  lazy/eager binding, versioned symbols where the format supports them), import-library generation
  from `.def`-like declarations. Generalises E18.7 (Windows libraries) and E16.2 (ELF dynamic). Src 0563 0197
  0164 0217 tasks/0369 tasks/0453. *(T685–T688)*
- **E16.11 Universal / multi-architecture artifacts** — explicit multi-target artifact composition
  (Mach-O universal x64+arm64 first; bundle formats elsewhere), never implicit. Src tasks/0453 §194.29. *(T689–T692)*
- **E16.12 Windows on ARM64** — PE/COFF ARM64, Windows ARM64 ABI, reuse of the AArch64 backend.
  Src 0181 0193 tasks/0453. *(T693–T696)*
- **E16.13 iOS AArch64 & iOS Simulator Mach-O target** — Mach-O 64-bit arm64 (`aarch64-apple-ios`) and arm64 simulator (`aarch64-apple-ios-sim`), `LC_BUILD_VERSION` load commands, iOS SDK sysroot discovery, UIKit event loop / `UIApplication` & `CAMetalLayer` window surface shim, code-signing/entitlements boundary, and simulator execution harness. Src 0193, 0196, 0217, 0220, 0587, 0804, 0805, 0807, 0810, 0846 §13, ADR-0038. *(T697–T699)*
- **E16.14 Bootloader & OS-kernel capability (x86-64)** — owner requirement REQ-OWNER-011, ADR-0057 (the "Rust model": the language and compiler provide primitives; OS-specific code is optional examples outside core/std). Core primitives: `x86_64-uefi` target and `.efi` (PE32+ `EFI_APPLICATION`, `extern "efiapi"` = Win64), `x86_64-none` higher-half kernel image (`--code-model kernel`, `--image-base`), `unsafe asm` privileged instructions, local labels, `.code16`/`.code32` modes, `sym()`/`const()` operands with 16/32-bit relocations resolved by T528 `--format bin`, the no-SIMD kernel feature set (`AX_TARGET_FLOAT_DISABLED`) and `@save_simd` interrupt handlers, the QEMU/OVMF boot harness (REQ-OWNER-010; WSL qemu-system-x86_64 10.2.1 + OVMF 2025.11). Builds on T513 (freestanding), T514 (`@global_allocator`, OS-free core) and T528 (raw binary). Optional examples in `examples/os/` (UEFI bindings + loader, x86-64 kernel helpers, `axkern` demo) at priority 1090+. **No gate depends on E16.14** (owner: not a P23 prerequisite). Src SPEC-92 (T699a), SPEC-52, SPEC-55, SPEC-88, SPEC-89, 0097 §12 §38, 0220 §11–13. Exit (not gated): `axkern` boots under QEMU/OVMF through the Axiom UEFI loader, takes timer interrupts, switches two threads, and a ring-3 syscall prints `Xin chào thế giới` over serial with exit value 0x31; a BIOS boot image goes real → protected → long mode and prints over debugcon. *(core T699a–T699h; optional examples T699i–T699k)*
Exit: full run suite on each tier-1 target (Windows x64, Windows ARM64, Linux x64, Linux AArch64,
macOS AArch64); WASM/RISC-V/iOS tier-2; the artifact matrix below is green.

Artifact matrix (E16.10–E16.13; ✔ = must be produced *and* consumed with tests):

| Target | executable | static lib | dynamic lib | notes |
|---|---|---|---|---|
| x86_64-windows | `.obj` (T026), `.exe` (T028) — core | `.lib` (E18.7) | `.dll` + import `.lib` (E18.7) | first target |
| aarch64-windows | PE32+ ARM64 | `.lib` | `.dll` | E16.12 |
| x86_64-linux | ELF (E16.9) | `.a` | `.so` (E16.2) | static first |
| aarch64-linux | ELF | `.a` | `.so` | E16.3 |
| aarch64-macos | Mach-O | `.a` | `.dylib` | E16.4; universal with x86_64 (E16.11) |
| aarch64-ios | Mach-O 64-bit | `.a` | `.dylib` (Framework) | E16.13 |
| aarch64-ios-sim | Mach-O 64-bit (simulator) | `.a` | `.dylib` (Framework) | E16.13 |
| aarch64-android | ELF PIE | `.a` | `.so` (JNI) | E16.5 |
| wasm32 | `.wasm` module | object archive | — (component model later) | E16.6, tier-2 |
| riscv64-linux | ELF | `.a` | `.so` | E16.7, tier-2 |
| x86_64-uefi | `.efi` (PE32+ `EFI_APPLICATION`) | — | — | E16.14, not gated (ADR-0057) |
| x86_64-none | PE32+ kernel image (`--code-model kernel`), `--format bin` | — | — | E16.14, not gated (ADR-0057) |

### P17 — Debugging & runtime introspection
- **E17.1 Debug IR + CodeView/PDB (Windows)** — Src 0190 0191. *(T700–T703)*
- **E17.2 DWARF (ELF/Mach-O)** — Src tasks/0596. *(T704–T707)*
- **E17.3 Unwinding & backtraces on all targets** — Src 0188 tasks/0700. *(T708, T068, T709, T710)*
- **E17.4 Debugger contract & symbolication** — Src 0100 0147 tasks/0811. *(T711–T714)*
- **E17.5 Profiler & performance introspection** — Src tasks/0572 tasks/0730. *(T715–T718)*
- **E17.6 Sanitizers & runtime verification** — Src tasks/0599 tasks/0733. *(T719–T722)*
- **E17.7 Trace & replay** — Src tasks/1058 (AXREPLAY) 0147. *(T723–T726)*
- **E17.8 Coverage-guided & structure-aware fuzzing** — Coverage instrumentation (-fsanitize-coverage=trace-pc-guard) & 64 KiB shared-memory map, crash-isolated Coordinator + Worker runner, Arbitrary trait & @derive(Arbitrary) from P14 TypeInfo reflection, axiom test --fuzz CLI, and deterministic < 1.0s corpus replay regression conformance. Src tasks/0386 §95, tasks/0375 §62, tasks/0381 §100, SPEC-99, ADR-0039. *(T727–T730)*
- **E17.9 Static C++ zero-day vulnerability scanner & SARIF 2.1** — Fast O(CFG) MIR abstract interpretation detecting 10 C++ 0-day classes across unsafe/FFI boundaries (alloc overflow, truncating casts, static UAF/double-free, stack pointer escape, union type confusion, padding infoleak, TOCTOU race, path traversal, command injection), axiom audit --zero-day, --deny-zero-day-patterns, @suppress, SARIF 2.1 emitter, and real-world CVE-modeled exploit-litmus suite. Src SPEC-151, ADR-0039. *(T731–T734)*
Exit: step-through debugging in a standard debugger on Windows and Linux; sanitizer suite.

### P18 — Compiler architecture 2.0
- **E18.1 Query engine / semantic database** — demand-driven queries, cycle handling, invalidation.
  Src tasks/0530 tasks/0533 tasks/0781 tasks/0384. *(T752–T755)*
- **E18.2 Incremental compilation** — API/semantic/codegen fingerprints (0152 §78). Src 0142
  tasks/0778. *(T756–T759)*
- **E18.3 Parallel compilation** — Src tasks/0530 tasks/0790. *(T760–T763)*
- **E18.4 Artifact format & module interface files** — Axiom object/LTO/semantic package sections.
  Src tasks/0787 tasks/0739. *(T764–T767)*
- **E18.5 Pass contracts & proof-carrying transformations** — Src tasks/0578 tasks/0545. *(T768–T771)*
- **E18.7 Windows x64 artifact kinds: static `.lib`, `.dll` + import `.lib`** — owner requirement
  REQ-OWNER-006; first P18 tasks (P18 opens right after P10). COFF archive writer/reader, `--kind
  exe|obj|lib|dll`, PE DLL with exports/DllMain initialiser/.reloc, import-library generation;
  consume third-party .lib/.dll. The C core emits only .obj/.exe but reserves these kinds (SPEC-04).
  Src 0164 0217 0563 0186 0187 tasks/0369. *(T772, T750, T751, T773)*
- **E18.6 Separate compilation, multiple objects, archives, section GC** — Src 0164 0217 0099
  tasks/0369. *(T774, T067, T775, T776)*
Exit: no-op rebuild < 100 ms on the compiler itself; edit-one-private-fn rebuild re-typechecks only
that module.

### P19 — Developer tooling
- **E19.1 LSP server** — diagnostics, go-to-definition, hover, completion, rename. Src 0101 tasks/0374. *(T800–T803)*
- **E19.2 Formatter (canonical form)** — Src tasks/0476 (canonical language form). *(T804–T807)*
- **E19.3 Refactoring engine** — Src 0101. *(T808–T811)*
- **E19.4 Diagnostics UX 2.0 & AI-agent interface** — machine-readable fixes, explain codes. Src 0146
  tasks/0360 tasks/0421. *(T812–T815)*
- **E19.5 Documentation generator & test framework UX** — Src tasks/0418 tasks/0361. *(T816–T819)*
Exit: VS Code extension using the LSP; formatter idempotence over the whole corpus.

### P20 — Build system & package ecosystem
- **E20.1 Build graph & driver** — Src 0168 tasks/0356 tasks/0372 tasks/0411. *(T850–T853)*
- **E20.2 Package manager, resolution, lockfiles** — Src 0098 tasks/0412 tasks/0446. *(T854–T857)*
- **E20.3 Registry & distribution** — Src tasks/0665. *(T858–T861)*
- **E20.4 Hermetic/reproducible builds & supply-chain trust** — Src tasks/0590 tasks/0449 tasks/0772. *(T862–T865)*
- **E20.5 ABI stability, versioning, binary compatibility** — Src 0104 tasks/0452. *(T866–T869)*
- **E20.7 Axiom dynamic components: plugins, hot-reload, versioned Axiom ABI** — Axiom-to-Axiom
  dynamic libraries with a stable, versioned interface (not just C ABI), component discovery/loading,
  hot-reload with state hand-off, ownership/capability rules preserved across the boundary.
  Src tasks/0584 tasks/0583 0104 tasks/0739 tasks/0856. *(T870–T873)*
- **E20.6 SDK / sysroot / toolchain distribution** — Src tasks/0605 tasks/1034. *(T874–T877)*
- **E20.8 Polyglot FFI, C header importer & multi-language SDK export** — Pure-Axiom C99/C11 FFI header preprocessor & parser (axiom bindgen <header.h>, cleanly rejecting C++), ForeignInterface IR lowering to C99 .h, zero-build Python ctypes, Swift module.modulemap/.swift, Kotlin JNI .kt, and TypeScript .d.ts/WASM ESM glue, and axiom build --export-sdk CLI. Src SPEC-117, ADR-0039. *(T878–T881)*
Exit: multi-package workspace builds reproducibly from lockfile on two machines.

### P21 — Standard library completion
- **E21.1 Collections breadth & data-oriented storage** — deque, B-tree map, SoA helpers, handles/
  generational storage. Src 0210 tasks/0348 tasks/0349 tasks/0608. *(T900–T903)*
- **E21.2 Text & Unicode complete** — normalization, segmentation, case mapping, linear-time bounded-memory Thompson PikeVM / Lazy DFA std.regex (zero backtracking, Unicode-aware, cancellable). Src tasks/0332 0089, ADR-0039. *(T904–T907, T936)*
- **E21.3 OS: fs, process, env, signals, IPC** — Src tasks/0335 tasks/0443, plus live stateful hot-reload CLI runner axiom dev --hot. *(T908–T911, T937)*
- **E21.4 Networking** — sockets, DNS, async integration, hardened pure-Axiom TLS 1.3 + strict RFC 5280 DER X.509 + OS system root trust store + HTTP/1.1 & HTTP/2 with Rapid Reset CVE-2023-44487 / CONTINUATION / HPACK caps + WebSocket/SSE framing. Src tasks/0461 tasks/0335, ADR-0039. *(T912–T915)*
- **E21.5 Time & clocks** — Src tasks/0440 tasks/0464. *(T916–T919)*
- **E21.6 Virtual memory & memory mapping** — Src tasks/0437. *(T920–T923)*
- **E21.7 Serialization & binary data model** — Src tasks/0650 tasks/0742 tasks/0841, SIMD-accelerated std.json with exact scalar fallback + derive(Serialize). *(T924–T927)*
- **E21.8 Crypto primitives & secure memory** — hashes, RNG, constant-time utilities, WebPKI & TLS 1.3 crypto primitives in std.crypto (AES-128/256-GCM with @multiversion + constant-time bit-sliced fallback & constant-time GHASH, ECDSA P-256, RSA-PSS), complete modern suite (SHA-384, SHA-3/SHAKE/Keccak, Argon2id & PBKDF2 password hashing with ZeroizeOnDrop and bounded DoS limits, AES-CTR/CBC/KW, constant-time Base64/Hex), and quarantined std.crypto.legacy (SHA-1, HMAC-SHA1, MD5, bit-sliced constant-time DES/3DES) for legacy RFC 6455/6238 compatibility. Src tasks/0467, SPEC-127, ADR-0039. *(T928–T931, T938, T948, T949)*
- **E21.9 Allocators: pool, custom and concurrent allocators** (basic arenas + typed ID tables are
  core, T073a) — Src 0106 0036 tasks/0280, production HardenedAllocator (IsoHeap: TypeId-isolated partitions, zero-on-free, 64-slot quarantine ring, XOR freelist cookies, guard pages). *(T932–T935, T939)*
- **E21.10 Cross-OS native async reactors** — Linux io_uring + epoll dual-engine reactor with container/seccomp probe fallback & IoOpState.CancellingZombie DMA write-after-free safety, macOS/iOS kqueue/kevent64 async reactor, WSL2 and Windows mock test harness. Src SPEC-129, REQ-RT-156, REQ-ASY-158, ADR-0039. *(T940–T943)*
- **E21.11 FastAPI-grade std.web HTTP(S) application server** — Radix tree router, FromRequest typed extractors & dependency injection validated via comptime TypeInfo reflection without runtime RTTI, @derive(Validate) with RFC 9457 422 JSON errors, comptime OpenAPI 3.1 /openapi.json extraction, air-gapped offline /docs explorer via @embed_str, hardened HTTPS/H2 server, Slowloris and max_body_bytes DoS defenses, path-traversal resistant StaticDir, streaming Multipart uploads, and SSE/WebSocket streaming. Src SPEC-152, ADR-0039. *(T944–T947)*
Exit: std API reference complete; std conformance suite on all tier-1 targets.

### P22 — GPU & heterogeneous computing
- **E22.1 Execution domains & kernel model** — Execution domain boundaries, `@kernel` legality, thread grid/block SIMT intrinsics, host-device cross-domain ownership rules. Src 0096 0139 0120 tasks/0299. *(T950–T953)*
- **E22.2 Device memory & ownership across devices** — Address space capabilities, `DeviceBuffer<T>`, explicit host-device transfers, `InFlight<B>` token async lifetime tracking, single ownership model mapping, value-preserving copy elision, and hardware-independent CPU↔GPU race checks. Src 0120 0139 tasks/0626, ADR-0040. *(T954–T957)*
- **E22.3 GPU codegen backend (SPIR-V & HLSL/DXIL)** — AGIR lowering, kernel fusion, CFG structurization, SPIR-V 1.6 binary emitter, and native Windows `AGIR -> HLSL` + DXIL container emission with `dxcompiler.dll` & root signature reflection. Src tasks/0626, 0846 §44–50, ADR-0038. *(T958–T961, T966)*
- **E22.4 Host runtime (Vulkan/D3D12 compute)** — Heterogeneous device discovery, `DeviceManager`, Vulkan and D3D12 compute command recording, pipeline state, queue submission, orthogonal memory topology discovery (D3D12 `ARCHITECTURE1` with `NodeIndex = 0`, Vulkan per-memory-type `HOST_COHERENT`, ReBAR > 256 MiB aperture) with custom heaps (L0 UMA vs L1 ReBAR) and unified `GpuMemoryBudget` (`DXGI_MEMORY_SEGMENT_GROUP_LOCAL` on UMA). Src tasks/0626, 0846 §5–9, §37–43, ADR-0040. *(T962–T965)*
- **E22.5 Apple Metal backend & MSL codegen** — Metal Shading Language (`AGIR -> MSL`, `.metal`) source emitter, argument buffer reflection, Apple Metal host driver (`std/sys/gpu/metal`) for macOS (`NSWindow`/`CAMetalLayer`) and iOS (`UIView`/`CAMetalLayer`) via Objective-C runtime / `Metal.framework` (`MTLDevice`, `MTLCommandQueue`, `MTLLibrary`, `MTLComputePipelineState`, `MTLRenderPipelineState`, `MTLSharedEvent`), and Apple Silicon zero-copy `UnifiedBuffer` fast-path. Src 0096, 0139, 0846 §13, §44–48, ADR-0038. *(T967–T970)*
- **E22.6 Native raster graphics pipeline, surface/swapchain & software rasterizer fallback** — Graphics shader stages in AGIR (`@vertex`, `@fragment`) with type-checked inter-stage interface, textures (`Texture1D/2D/3D/Cube`, `StorageTexture`), samplers, `GraphicsPipeline` (vertex layouts, primitive topology, rasterizer state, blend, depth/stencil, MSAA, MRT), `RenderPass`, multi-backend native `Surface` & `Swapchain` lifecycle (Win32 `HWND`, macOS/iOS `CAMetalLayer`, Linux Wayland/X11, Android `ANativeWindow`, HTMLCanvas; VSync/Mailbox, resize/recreation, sRGB/HDR), and the deterministic CPU Software Rasterizer fallback (`std/sys/gpu/software`, 0846 §78–79) for pixel-perfect headless CI verification. Src 0846 §10–56, §78–90, §230–240, ADR-0038. *(T971–T975)*
- **E22.7 WebGPU backend & WGSL codegen** — WebGPU Shading Language (`AGIR -> WGSL`) source emitter, address-space mapping, WGSL syntax validator, and `std/sys/gpu/webgpu` host/WASM bridge (`navigator.gpu` / native WebGPU C ABI) enabling seamless GPU compute and graphics on `wasm32` (`E16.6`) and native platforms. Src 0846 §13, §47, §217, ADR-0038. *(T976–T979)*
- **E22.8 GPU AI acceleration (subgroups, f16/bf16, cooperative matrix) & runtime shader hot-reload** — Capability-gated SIMT Subgroup collectives (`subgroup_size`, `subgroup_shuffle`, `subgroup_broadcast`, `subgroup_ballot`, `subgroup_reduce_add/min/max`), half-precision `f16` and `bf16` device storage & compute, Cooperative Matrix / Tensor Core MMA (`TileMatrix<T, M, N, K>`, `mma_sync`) lowering across SPIR-V (`OpTypeCooperativeMatrixKHR`), HLSL/DXIL WaveMMA, and Apple MSL (`simdgroup_matrix`), plus safe runtime live shader and pipeline hot-reload (`std/gpu/hot_reload`, 0846 §252–254) with ABI compatibility verification and atomic frame-boundary swapping. Src 0096, 0139, tasks/0459, tasks/0468, tasks/0470, 0826 §601.112, 0846 §252–254, ADR-0038. *(T980–T984)*
- **E22.9 OpenGL 4.5+ / OpenGL ES 3.1+ compatibility backend & AGIR -> GLSL** — Compatibility backend conforming to 0846 §216 (explicit architecture, zero global GL state leakage), compiler/target/glsl GLSL 450 & ESSL 310 emitter with [0, 1] clip-space Z and Y-flip normalization, std/sys/gpu/opengl thread-safe WGL/EGL/GLX driver with DSA / shadow state tracker, and headless FBO & Software-Rasterizer differential conformance suite. Src 0846 §216, SPEC-138, ADR-0039. *(T985–T988)*
- **E22.10 Unified Memory Architecture (UMA), Zero-Copy Host Import & Coherency Verification** — Orthogonal memory topology (`GpuMemoryTopology`: `DiscretePool`, `UnifiedSystemPool`, `CoherentMultiPoolNuma`), type-safe host memory import (`HostImport.read` / `write` / `region` from `Mmap` / `MmapMut` / `VirtualRegion`, Android `AHardwareBuffer`, Linux `dma-buf`), value-preserving zero-copy domain handoffs (`InFlight<B>`, `.into_device(self)`, `shared_read_views()`), hardware API precision (D3D12 `NodeIndex = 0` / custom heap L0 vs L1 ReBAR, Vulkan per-memory-type `HOST_COHERENT` cache maintenance, DXGI UMA local segment group, Metal 16 KiB page size & Jetsam/swap budget integration), and headless 4-topology conformance with simulated cache poisoning and software ICDs (WARP / Lavapipe). Src ADR-0040, SPEC-139, REQ-OWNER-009, REQ-OPT-347. *(T989–T992)*
Exit: kernel and graphics conformance examples run on physical GPU (Vulkan, D3D12, Metal, WebGPU) and CPU software fallback with bit-for-bit oracle-checked results.

### P23 — v1.0 conformance, freeze, release
- **E23.1 Full conformance suite & compiler qualification** — Src 0017 0145 0150 tasks/0602. *(T1000–T1003)*
- **E23.2 Global contradiction audit & spec freeze** — Src 0151 0121 tasks/0603. *(T091, T1004–T1006)*
- **E23.3 Release engineering** — binaries, installer, docs site, versioning policy — Src 0145 others/0149 0150 0151 tasks/0604. *(T1007–T1010)*
Exit: Axiom v1.0 tagged; `reqcov.py --strict` shows every v1-core and v1-full requirement implemented.

### P24 — Ecosystem runtimes (post-v1, deferred)
Application-domain libraries from the corpus, catalogued as `post-v1` requirements (chunk C18 of the
extraction; `EPIC(E24.n)` in the catalogue). Planning task T224 and gate T324 are created
**deferred** and only start when the project owner explicitly schedules them.
- **E24.1 AI serving & agents** — model serving runtimes, agent frameworks.
- **E24.2 GUI & windowing** — windowing, widgets, input, text rendering.
- **E24.3 Audio & media** — audio graphs, codecs, media pipelines.
- **E24.4 Graphics** — rendering engines and scene runtimes on top of P22.
- **E24.5 Scientific computing & ML** — tensors, linear algebra, training runtimes.
- **E24.6 Databases & storage engines** — embedded stores, query engines.
- **E24.7 Distributed systems** — RPC, consensus, cluster runtimes.
- **E24.8 Domain runtimes** — finance, transport and the other application domains of the corpus.
- **E24.0 General post-v1 backlog** — deferred features not part of any specific epic.
- **E24.9 Ecosystem (post-v1)** — unspecified ecosystem projects. — finance, transport and the other application domains of the corpus.
Exit (phase): defined by T224 per epic when the owner schedules P24.

## 4. How a planning task expands a phase (standard, so all phases look alike)

1. Read this file's section for the phase, the catalogue rows with `EPIC(E<phase>.*)`, the phase's
   sources, and the gate reports of the phases it depends on.
2. For each epic create **3–10 tasks**, each finishable by one agent in one sitting (≤ ~1–2k changed
   lines), owner = area owner (frontend/semantics/backend/stdlib/qa/architect), `paths` narrow,
   `spec:` refs, `covers:` requirement ids, acceptance expressed as tests (positive + negative), plus
   the standard DoD lines, and `model:`/`gate_model:` by the axiom-tasks model rule. Start each epic with a spec task (architect) when the canonical `spec/`
   lacks that area — never implement from raw docs alone. **Cross-phase prerequisites:** when this
   file says an epic needs another phase (E15.5 needs P12; P16 needs P13; P20 needs P16 and P18; …),
   every task of that epic gets `depends` on that phase's gate task (E15.5 tasks → T312). Shared
   files go in `locks:`, single-owner files in `paths:` (ADR-0005 §14).
3. IDs: next free numbers from `T400` upward in phase blocks of 50 (`T400–T449` P11, `T450–T499`
   P12, … `T1050–T1099` P24), taken with `taskctl.py new-id --phase <P>`. Titles: `<Epic id> <short
   title>` (e.g. `E11.2 Atomic<T> lowering x64`).
4. Make the phase gate task T3NN depend on every task of the phase; add a QA conformance task per
   epic that has an exit criterion. Phase gates use `gate_model: opus` and the gate rule R9.
5. Update catalogue statuses `EPIC(...)` → task ids; run `taskctl.py validate`,
   `reqcov.py --strict` and `harness_check.py`; record the expansion in the change log below.
6. Scope not covered by any epic → ADR proposing a new epic (added here), not a stray task.
7. **Follow-up tasks outside a planning task** (unblock splits, gap tasks found by T076 or a gate,
   fix tasks): a letter suffix of the task they derive from (`T048c`), or the next free id of the
   phase from `taskctl.py new-id --phase <P>` — `T112–T199` for P0–P10, the phase block for P11+
   (ADR-0005 §9). Never an id from the `T2NN`/`T3NN` ranges, never a retired id. A task replaced by
   a split is closed with `taskctl.py supersede`.

## 5. Change log

| Date | Change | ADR |
|---|---|---|
| 2026-10-10 | T122 created as a prerequisite for T121 to add AxLocation tracking to MIR data structures, allowing diagnostics to report accurate source locations. | ADR-0021 |
| 2026-10-10 | T121 rescoped to include bootstrap/axiom0/src/driver/pipeline.c in paths to allow pipeline integration | ADR-0020 |
| 2026-10-10 | T046 split into T120 (place model, copy classification, pipeline registration) and T121 (move dataflow analysis, use-after-move/partial-move diagnostics) due to complexity of dataflow logic | ADR-0019 |
| 2026-10-06 | T022 (VS0 gate) unblock: fix tasks T114 parser, T115 typeck/driver, T116 MIR builder, T117 interpreter (after T116); T022 depends on all four and owns `tools/ci.ps1`; T069 depends on T061 (selfhost-subset rule d) | ADR-0016 |
| 2026-10-01 | Audit 2026-09-30 (4 lenses) applied. Oracle host interface: T061c; std runs under the interpreter (R8 wording) | ADR-0002 |
| 2026-10-01 | Backend robustness: ABI lowering as a LIR pass, machine-IR verifier, stack probes, `--stack-reserve` (T025 narrowed, new T025b; T027, T028, T037, T086) | ADR-0003 |
| 2026-10-01 | Self-host subset additions: wrapping/bit intrinsics (T034/T037), constant tables in `.rdata` (T061, new T061d), stored views (T045/T048), HashMap insertion order + shared hash (T007/T069/T073), generic drop glue (new T054b), derive Hash/Ord (T056), control/pattern forms (T031, T038, new T038b) | ADR-0004 |
| 2026-10-01 | Plan structure: `native-after` tests and VS1 reduced to 0263 VS#1 (T021, T028, T029, T033…); shared files split per area/command with `locks:`; gates PASS-or-BLOCKED with XFAIL (new R9); vertical frontend slice (T014 → T011, new T015b); T018 waits for T045; T017 waits for T111; T060 opens after the P5 gate; T034 ∥ T033 and T043 ∥ T042; only board-editing tasks are critical; self-compile budget with a conditional R7 exception; splits T025b, T038b, T048b, T054b, T061b, T061c, T061d, T071b, T071c, T074b; T076 must split the port tasks; follow-up id rule (§4.7); P24 epics E24.1–E24.8 and deferred gate T324; phase gates on Opus; R6 listed before R7 | ADR-0005 |
| 2026-10-01 | Bootstrap forms (Drop, `char` cast, `len`, derive(Copy), Option/Result, sub-range views), manifest `axiom.toml`, std root discovery, console output | ADR-0006 |
| 2026-09-29 | Baseline roadmap P0–P24, epics E11–E24, rolling-wave frame (T2NN plan / T3NN gate) | — |
| 2026-09-30 | Core constructs completed: T061a minimal raw pointers/unsafe/intrinsics (needed by Box/Vec/FFI; E13.1 extends it), slices in T048/T051, if-let/while-let/destructuring in T038 | self-host needs |
| 2026-09-30 | Text & scalars before self-host: `char` in T034/T010, char + UTF-16 primitives in T071, chars() in T073, W APIs only in T074; floats entirely in E12.2 (not in axiom0), float formatting removed from T071 | owner decision |
| 2026-09-30 | R8 std in Axiom as early as possible: T065 → T051+T060, T069 → T056+T060, T073 +T059, T075 +T062 | owner remark |
| 2026-09-30 | Self-host std subset completed: T073a arenas + typed ID tables (from E21.9), sort (T070), StringBuilder/format/parse/ByteBuf (T071), binary files/path/dir listing/clock (T074); subset defined early in T003a | self-host needs |
| 2026-09-29 | E18.7 Windows x64 .lib/.dll + import lib right after self-hosting (T750, T751); E13.7 reduced to module-relative bindings; C core emits .obj/.exe only | REQ-OWNER-006 |
| 2026-09-29 | Output/library coverage: E16.10 artifact kinds & library matrix, E16.11 universal binaries, E16.12 Windows ARM64, E12.5 CPU multiversioning, E20.7 Axiom dynamic components; artifact matrix table | owner review of specs |
| 2026-09-29 | New epic E13.7 module-relative bindings + PE DLL output (REQ-OWNER-005) | ADR-0001 §5-6 |
| 2026-09-29 | New epic E13.6 fixed-address declarations (owner requirement REQ-OWNER-003) | ADR-0001 |
| 2026-09-29 | R7 minimal C: T058→E14.4, T061 trimmed to const items (rest E14.1), T063→E15.8, T064→E15.4, T066→E16.9, T067→E18.6, T068→E17.3; P15 opens right after P10; new T003a core extensibility contract + exact self-host subset | owner decision |
| 2026-10-10 | T047 rescoped to add locks for own.c, typeck.c, verify.c, and target verify.c so it can integrate analysis | ADR-0023 |
| 2026-10-10 | T048b rescoped to remove sub-ranges and disjoint splits into new task T126 to manage size. | ADR-0026 |
| 2026-10-11 | T128 rescoped to only handle explicit drop(x) builtin. Implicit block cleanup and destructors split into new task T131. | ADR-0029 |
| 2026-10-14 | Port sub-tasks T077–T085: "≤ 1,500 lines of Axiom" removed as an acceptance criterion; ~1.5k is a split guide only (AXS-SELF-004). Ports already sat at 1,498–1,499 lines with packed lines | owner review |
| 2026-10-17 | Relax artificial linear dependencies in P10 port sub-tasks to match true C module DAG: T083a → T082d, T083b → T082e, T084a → T082d, T085a → T077, T084d → T085a, T084c → T084b+T084d (paths `compiler/target/x64`), T085c → T084+T085b | owner remark |
| 2026-10-19 | New P10 fix task T134 (AX0-FIX-01, priority 0): wrapping/bit intrinsics, `assert`, `panic` were interp-only by name (native compiled placeholder bodies: vacuous native asserts, constant hash); lower them in MIR for both executors, unknown `@intrinsic` becomes a compile error, sweep vacuous native tests; T086 → T134 | ADR-0004 §1, SPEC-03 |
| 2026-10-19 | Standing QA rule after T134 (owner-approved): a native PASS must be proven to check something — axiom-qa Gate protocol 4a (native leg pins an observable result; `assert`-only legs FAIL until T134; T134 canaries in every full suite; liveness spot-check) and axiom-testing §Differential testing. New P10 task T139 (axiom-qa, locks `tools/axtest.py`): run-test interp/native agreement + `WEAK-NATIVE` report; T139 → T134; T086 → T139 | owner decision |
| 2026-10-20 | Oracle-independence audit (2026-10-19, 4 BLOCKER/7 MAJOR/3 MINOR) applied: new P10 tasks T140 AX0-FIX-02 (u64/usize div/rem/mul overflow, isize/usize shift width; axiom0 + port; Python integer table), T141 AX0-FIX-03 (implicit Drop of scalar/pointer-field structs; remove std `DropGlue` workaround; destructor-symbol collisions), T142 (objdump validation of real exe/obj; manifests use `{compiler}`), T143 (GNU-as encoder table widened + Axiom twin), T144 (selfhost bundle freshness), T145 (native-evidence sweep), T146 AX0-FIX-04 (statement terminator enforced; parser silently dropped code); T134 hash acceptance against Python vectors; T139 adds `stdout-file:` LIR/HIR golden comparison and depends on T140; T086 gains the independent-subset acceptance and depends on T140–T146; T087 runs the subset with axiomc2; lockstep axiom0+port fix rule until the freeze; T028 cross-link oracle → T142 objdump now + T751 (E18.7) later; OI-12 → T213, OI-13 → T221 | ADR-0034 |
| 2026-10-20 | axiomc/axiom0 parity plan (T085 QA finding 3: 144/268 corpus programs not byte-identical, 22 run differently): new P10 tasks T147 AX0-FIX-05 (object-local deterministic `.Lstr.<f>.<k>`/`.Lpanic.<n>` data symbols + index-based local-symbol linking, axiom0 + port; priority 0 after T146), T148 (`build`-path call ABI parity, `inspect` == `build`; after T147), T149 (port MIR builder: missing slice/`as char` checks, `for` step, field index, temporaries), T150 (port intrinsic table + raw-pointer typing), T151 (typeck generics + typeck stack overflow), T152/T153 (closures; trait items; after T151), T154 (backend parity: narrow extension, -O1, const tables), T155 (native lexer panic on 20-digit literals), T156 (dump + diagnostic parity, oracle compares dumps, registry empty; after T147–T155); all depend on T146 (last AX0-FIX writer of `compiler/`); T086 depends on T147–T156 and requires an empty `known_divergent.txt`; zero-tolerance rule (no accepted byte-difference class) and registry maintenance rule for T134/T140/T141/T146 and every later task | ADR-0035 |
| 2026-10-23 | T141 follow-ups: assignment-drop rule (view places drop, raw-pointer stores never drop) recorded in SPEC-03 AXS-SEM-043 / SPEC-12 AXS-DROP-007; raw pointers are not capabilities and view locals die before scope-end owner drops (SPEC-11 AXS-CAP-008/009); language `Drop` identified by resolution (AXS-DROP-008); index auto-deref through views specified (AXS-SEM-047) and deferred to new epic E14.5 by R7; new P10 tasks T157 AX0-FIX-06 (capability false `AX_CAP_OUTLIVES_OWNER`), T158 AX0-FIX-07 (`Drop` identity + `hir_postprocess_items`/pipeline.c renaming agreement), T159 AX0-FIX-08 (verifier drop checks on real bodies), T160 (project-mode std test for `Arena` implicit drop); T139 per-test leg serialisation (`dir.ax` race), T147 restores string literals in `qa_t140_edge_matrix.ax`, T149 adds the element-store-through-view drop test; T086 depends on T157–T159 | ADR-0036 |
| 2026-10-30 | T153 unblock: `compiler/mir/builder.ax` added to T153 `paths:` (associated-const `Type.CONST` operand case; no concurrent owner); new P10 task T161 AX0-FIX-09 (trait default methods instantiated per implementing type, axiom0 + port + interpreter lockstep; REQ-TRT-005/011), depends on T153; T086 depends on T161 | unblock-T153 |
| 2026-10-31 | Added owner requirement REQ-OWNER-008 to E13.6 (`@at`): low-level/unsafe code can obtain the memory address of any function (`fn`, `extern fn`, `@at fn`) or variable/static (`static`, `static mut`, `@at` item, local, field/element place) via `address_of` / `address_of_mut` / `addr_of` and pointer/fn-pointer `as usize` casts | ADR-0001 §7 |
| 2026-11-01 | T086 (Stage-1 gate) unblock: new P10 fix task T162 (`owner: axiom-semantics`) fixes 8 port/test defects blocking `axiomc1` full-suite pass (`compiler/interp/interp.ax` wrapping binops, `compiler/mir/builder.ax` + `bundle_common.py` unterminated join blocks in `interp_opt.session`, `bundle_common.py` `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` suppression vs duplicate `HIR_ITEM_STATIC` report in `typeck.ax`, `typeck.ax` + `verifier.ax` array-repeat `TY_INT_VAR` resolution, `compiler/mir/mir.ax` bare-place `MIR_OP_COPY` fallback, `pipeline.ax` + `interp_opt/session.ax` exit codes `124`/`125` and host CLI args, `interp_opt/session.ax` trait default-method `mir_map` aliasing after T161, and `gnu_as_vectors.ax` `gatecheck.py` rule (c) inline `xfail` comments + `qa_axiomc_cli_edges.test`); T086 depends on T162 | unblock-T086 |
| 2026-11-02 | T211 P11 phase expansion (`P11-concurrency-async`): expanded E11.1–E11.6 into 29 new tasks `T400`–`T428` alongside refined existing tasks `T088`–`T090` (32 tasks total across 6 epics: E11.1 6 tasks `T089, T400–T404`; E11.2 5 tasks `T405–T409`; E11.3 6 tasks `T090, T410–T414`; E11.4 6 tasks `T088, T415–T419`; E11.5 5 tasks `T420–T424`; E11.6 4 tasks `T425–T428`), converted all 417 `EPIC(E11.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T311` (`depends: [T211, T088–T090, T400–T428]`) | T211 |
| 2026-11-03 | T212 P12 phase expansion (`P12-numeric-floating-point-simd`): expanded E12.1–E12.5 into 30 new tasks `T450`–`T479` (30 tasks total across 5 epics: E12.1 6 tasks `T450–T455`; E12.2 7 tasks `T456–T462` including dedicated spec/implementation/QA stress-test tasks for `REQ-OWNER-007` complex mixed-type expression matrix Patterns A–D; E12.3 6 tasks `T463–T468`; E12.4 6 tasks `T469–T474`; E12.5 5 tasks `T475–T479`), converted all 335 `EPIC(E12.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T312` (`depends: [T212, T450–T479]`) | T212 |
| 2026-11-03 | T213 P13 phase expansion (`P13-low-level-systems-unsafe-frees`): expanded E13.1–E13.7 into 34 new tasks `T500`–`T533` (34 tasks total across 7 epics: E13.1 6 tasks `T500–T505` including `REQ-OWNER-008` `fn_addr`/`static_addr`/`address_of`/`@addr` spec, implementation, and QA conformance plus `T503` ADR-0034 §8 OI-12 external Windows x64 ABI gcc DLL oracle before FFI breadth `T504`; E13.2 5 tasks `T506–T510`; E13.3 5 tasks `T511–T515`; E13.4 5 tasks `T516–T520`; E13.5 4 tasks `T521–T524`; E13.6 5 tasks `T525–T529` for `REQ-OWNER-003` & `REQ-OWNER-008` `@at`/`@addr` fixed-address placement; E13.7 4 tasks `T530–T533` for `REQ-OWNER-005` module-relative bindings), converted all 434 `EPIC(E13.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T313` (`depends: [T213, T500–T533]`) | T213 |
| 2026-11-03 | T214 P14 phase expansion (`P14-comptime-2-0-reflection-genera`): expanded E14.1–E14.5 into 23 new tasks `T550`–`T572` alongside refined `T058` (24 tasks total across 5 epics: E14.1 6 tasks `T550–T555`; E14.2 5 tasks `T556–T560`; E14.3 5 tasks `T561–T565`; E14.4 5 tasks `T058, T566–T569`; E14.5 3 tasks `T570–T572` for `ADR-0036` §4 / `SPEC-03 AXS-SEM-047` index auto-deref through `view`/`mut_view`), converted all 512 `EPIC(E14.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T314` (`depends: [T214, T058, T550–T572]`) | T214 |
| 2026-11-03 | T215 P15 phase expansion (`P15-optimizer-2-0`): expanded E15.1–E15.8 into 30 new tasks `T600`–`T629` alongside refined `T063` and `T064` (32 tasks total across 8 epics: E15.1 5 tasks `T600–T604`; E15.2 4 tasks `T605–T608`; E15.3 4 tasks `T609–T612`; E15.4 4 tasks `T064, T613–T615`; E15.5 4 tasks `T616–T619` depending on P12 gate `T312`; E15.6 4 tasks `T620–T623`; E15.7 3 tasks `T624–T626`; E15.8 4 tasks `T063, T627–T629` scheduled first in P15), converted all 405 `EPIC(E15.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T315` (`depends: [T215, T063, T064, T600–T629]`) | T215 |
| 2026-11-03 | T218 P18 phase expansion (`P18-compiler-architecture-2-0`): expanded E18.1–E18.7 into 25 new tasks `T752`–`T776` alongside refined `T067`, `T750`, and `T751` (28 tasks total across 7 epics: E18.1 4 tasks `T752–T755`; E18.2 4 tasks `T756–T759`; E18.3 4 tasks `T760–T763`; E18.4 4 tasks `T764–T767`; E18.5 4 tasks `T768–T771`; E18.7 4 tasks `T772, T750, T751, T773` scheduled first in P18 for `REQ-OWNER-006` and `ADR-0034` §4 OI-07b GNU `ld` cross-linking; E18.6 4 tasks `T774, T067, T775, T776`), converted all 5,523 `EPIC(E18.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T318` (`depends: [T218, T067, T750–T776]`) | T218 |
| 2026-11-03 | T216 P16 phase expansion (`P16-targets-platforms`): expanded E16.9 and E16.1–E16.8, E16.10–E16.12 into 47 new tasks `T650`–`T696` alongside refined `T066` (48 tasks total across 12 epics: E16.9 4 tasks `T650, T066, T651, T652` scheduled first in P16; E16.1 4 tasks `T653–T656`; E16.2 4 tasks `T657–T660`; E16.3 4 tasks `T661–T664`; E16.4 4 tasks `T665–T668`; E16.5 4 tasks `T669–T672`; E16.6 4 tasks `T673–T676`; E16.7 4 tasks `T677–T680`; E16.8 4 tasks `T681–T684`; E16.10 4 tasks `T685–T688`; E16.11 4 tasks `T689–T692`; E16.12 4 tasks `T693–T696`), converted all 327 `EPIC(E16.*)` rows in `spec/requirements/CATALOG.md` to concrete task IDs, and wired `T316` (`depends: [T216, T313, T066, T650–T696]`) | T216 |
| 2026-11-03 | T217 P17 phase expansion (`P17-debugging-runtime-introspectio`): expanded E17.1–E17.7 into 27 new tasks `T700`–`T726` alongside refined `T068` (28 tasks total across 7 epics: E17.1 4 tasks `T700–T703`; E17.2 4 tasks `T704–T707`; E17.3 4 tasks `T708, T068, T709, T710`; E17.4 4 tasks `T711–T714`; E17.5 4 tasks `T715–T718`; E17.6 4 tasks `T719–T722`; E17.7 4 tasks `T723–T726`, all depending on P16 gate `T316`), mapped P17 catalogue rows (`REQ-DBG-116`–`REQ-DBG-121`, `REQ-ERR-001`–`REQ-ERR-003`) to concrete task IDs (`T068`, `T700`–`T726`), and wired `T317` (`depends: [T217, T316, T068, T700–T726]`) | T217 |
| 2026-11-03 | T219 P19 phase expansion (`P19-developer-tooling`): expanded E19.1–E19.5 into 20 new tasks `T800`–`T819` (20 tasks total across 5 epics: E19.1 4 tasks `T800–T803`; E19.2 4 tasks `T804–T807`; E19.3 4 tasks `T808–T811`; E19.4 4 tasks `T812–T815`; E19.5 4 tasks `T816–T819`, all depending on P18 gate `T318`), converted all 29 `EPIC(E19.1)` rows in `spec/requirements/CATALOG.md` (plus `REQ-TOOL-300`, `REQ-TOOL-297`, `REQ-TOOL-298`, `REQ-TST-112`) to concrete task IDs (`T800`–`T819`), and wired `T319` (`depends: [T219, T318, T800–T819]`) | T219 |
| 2026-11-03 | T220 P20 phase expansion (`P20-build-system-package-ecosystem`): expanded E20.1–E20.7 into 28 new tasks `T850`–`T877` (28 tasks total across 7 epics: E20.1 4 tasks `T850–T853`; E20.2 4 tasks `T854–T857`; E20.3 4 tasks `T858–T861`; E20.4 4 tasks `T862–T865`; E20.5 4 tasks `T866–T869`; E20.7 4 tasks `T870–T873`; E20.6 4 tasks `T874–T877`, all depending on P16 gate `T316` and P18 gate `T318`), mapped all P20 catalogue rows (`REQ-PKG-022`, `REQ-PKG-024`, `REQ-PKG-025`, `REQ-ECO-8734`, `REQ-ECO-8736`) in `spec/requirements/CATALOG.md` to concrete task IDs (`T850`–`T877`), and wired `T320` (`depends: [T220, T316, T318, T850–T877]`) | T220 |
| 2026-11-03 | T221 P21 phase expansion (`P21-standard-library-completion`): expanded E21.1–E21.9 into 36 new tasks `T900`–`T935` (36 tasks total across 9 epics: E21.1 4 tasks `T900–T903`; E21.2 4 tasks `T904–T907`; E21.3 4 tasks `T908–T911` including `ADR-0034` §8 OI-13 automated Windows ConPTY `WriteConsoleW` check for `Xin chào thế giới`; E21.4 4 tasks `T912–T915`; E21.5 4 tasks `T916–T919`; E21.6 4 tasks `T920–T923`; E21.7 4 tasks `T924–T927`; E21.8 4 tasks `T928–T931`; E21.9 4 tasks `T932–T935`, all depending on P11 gate `T311` and P13 gate `T313`), converted all 807 `EPIC(E21.1)` rows (plus `REQ-STD-171`–`REQ-STD-175`, `REQ-STD-177`) in `spec/requirements/CATALOG.md` to concrete task IDs (`T900`–`T935`), and wired `T321` (`depends: [T221, T311, T313, T900–T935]`) | T221 |
| 2026-11-03 | T222 P22 phase expansion (`P22-gpu-heterogeneous-computing`): expanded E22.1–E22.4 into 16 new tasks `T950`–`T965` (16 tasks total across 4 epics: E22.1 4 tasks `T950–T953`; E22.2 4 tasks `T954–T957`; E22.3 4 tasks `T958–T961`; E22.4 4 tasks `T962–T965`, all depending on P11 gate `T311`, P12 gate `T312`, and P16 gate `T316`), converted all 63 `EPIC(E22.3)` rows (plus `REQ-GPU-064`, `REQ-GPU-065`) in `spec/requirements/CATALOG.md` to concrete task IDs (`T950`–`T965`), and wired `T322` (`depends: [T222, T311, T312, T316, T950–T965]`) | T222 |
| 2026-11-03 | T223 P23 phase expansion (`P23-v1-0-conformance-freeze-releas`): expanded E23.1–E23.3 into 11 new tasks `T1000`–`T1010` alongside refined `T091` (12 tasks total across 3 epics: E23.1 4 tasks `T1000–T1003`; E23.2 4 tasks `T091, T1004–T1006`; E23.3 4 tasks `T1007–T1010`, all depending on P11–P22 gates `T311`–`T322`), converted `EPIC(E23.2)` (`REQ-CNF-001`) plus 15 P23 catalogue rows (`REQ-TOOL-001`, `REQ-CORE-021`, `REQ-TOOL-003`, `REQ-CORE-022`, `REQ-CONC-097`, `REQ-CAP-055`, `REQ-CORE-3133`–`REQ-CORE-3138`, `REQ-PKG-022`, `REQ-TST-112`, `REQ-ECO-8736`) in `spec/requirements/CATALOG.md` to concrete task IDs (`T091`, `T1000`–`T1010`, `T323`), leaving 0 `EPIC(...)` rows in `v1-core` and `v1-full`, and wired `T323` (`depends: [T223, T311–T322, T091, T1000–T1010]`) | T223 |
| 2026-11-06 | T610 unblock: clarified `SPEC-72 AXS-LOOP-011` (`OPT_INST_DISCRIMINANT` memory-read hoisting gate in `loops_can_hoist_inst`) and `AXS-BCE-004` / `AXS-LOOP-011` (whole-aggregate `OPT_INST_AGGREGATE` / `inst.mem_def != MEM_SSA_NONE` with `place.proj_count == 0` clobber checks in `bce_inst_clobbers_len_state` and `loops_region_clobbered_in_loop`); added `T610` to `T064` `depends:` to serialize `compiler/opt` path ownership | ADR-0037 |
| 2026-11-08 | T409 unblock: new P11 prerequisite fix task T429 (`owner: axiom-backend`) fixes sub-64-bit atomic MI size=8 overwrite in `compiler/driver/pipeline.ax` and struct-embedded `Atomic<T>` Pass-1a resolution in `compiler/types/typeck.ax`; T409 depends on T429 | unblock-T409 |
| 2026-11-09 | GPU & cross-platform expansion (ADR-0038, owner instruction "tiến hành đi"): expanded P16 with E16.13 iOS target (`T697–T699`) and P22 with E22.3 HLSL/DXIL (`T966`), E22.5 Apple Metal (`T967–T970`), E22.6 Raster Graphics & Software Rasterizer (`T971–T975`), E22.7 WebGPU (`T976–T979`), E22.8 GPU AI Acceleration & Hot-Reload (`T980–T984`); mapped all REQ-GPU-* and REQ-ECO-5958; wired P16 gate `T316` and P22 gate `T322` | owner directive / ADR-0038 |
| 2026-11-09 | Comprehensive systems, security, web, zero-day defense, OpenGL & complete crypto expansion (ADR-0039): integrated all 13 Red-Team refined proposals into active phases P12–P22; added E17.8 (coverage fuzzing T727–T730), E17.9 (static C++ 0-day scanner T731–T734), E20.8 (polyglot SDK export T878–T881), E21.10 (cross-OS async reactors T940–T943), E21.11 (FastAPI-grade std.web T944–T947), E22.9 (OpenGL 4.5+/GLES 3.1+ T985–T988); refined P12 (f16/bf16 T480), P13 (unsafe asm T534, hardened exploit shield T535), P14 (@embed_* T573, async gen fn T574), P16 (NEON/PAC+BTI T664a, std.ffi.objc T668a, WASM SIMD/JS T675a), and P21 (regex T936, hot reload runner T937, WebPKI crypto T938, IsoHeap T939, TLS 1.3/H2 T914, SIMD JSON T924/T925/T927, complete crypto T948, quarantined legacy crypto T949) | ADR-0039 |
| 2026-11-10 | Unified Memory Architecture (ADR-0040 revision, owner directive REQ-OWNER-009): synthesized comprehensive revision resolving all 39 Red-Team semantics & hardware findings; established orthogonal topology (GpuMemoryTopology: DiscretePool, UnifiedSystemPool, CoherentMultiPoolNuma), value-preserving zero-copy domain handoffs (InFlight<B>), single ownership model mapping, type-safe host imports (Mmap/VirtualRegion/AHardwareBuffer/dma-buf), hardware API precision (D3D12 NodeIndex, custom heap L0 vs L1 ReBAR, Vulkan per-memory-type coherence, DXGI local segment group, Metal 16 KiB page size & Jetsam/swap budget integration); created dedicated Epic E22.10 (T989–T992) wired to T322 with explicit E21.6 virtual memory dependencies; updated OWNER.md and CATALOG.md | owner directive / ADR-0040 |
| 2026-11-13 | Complete-suite gates (owner decision 2026-11-13, axiom-qa "No isolation exemption"): `_workspaces/baseline-failures.txt` created with the 87 pre-existing failing ids (T421-qa §4/§B/§C 78 ids + 9 ids reported by the T452 implementer); gate PASS requires failing ids ⊆ baseline, later-found pre-existing failures are admitted only by the architect (gate verdict BLOCKED meanwhile); 7 fix tasks by root cause — T434 derive-item dump leak (41), T435 selfhost drop fixtures (8), T436 selfhost driver/stage1 (3), T430 optimizer probe builds (15), T431 artifact/link/encode (8), T432 prelude/std after T406/T416 (5), T433 missing diagnostics + int128 (7), priorities 12–17, all but T430 after T452; T437 sound per-test result cache in `tools/axtest.py` keyed by compiler hash + compiler-reported `--dep-file` inputs + argv/mode/runner, selfhost bundle profile and longest-first scheduling (priority 11); T311 depends on the fix tasks; one baseline rule added to axiom-tasks SKILL.md | ADR-0041 |
| 2026-11-13 | T437 split for the per-task gate scope (owner: gate about 60-90 min, T437 first in line): T437a gate tooling, runner-only (`tools/` + `tests/smoke.list`), no dependency, priority 10 — result cache S1-S8 with superset-dep fallback, `--affected` (exact deps when cached, else grep rule + `tools/affected_map.txt`, derivation printed), `--smoke` (`tests/smoke.list`, ~20 min at `-j 2`), longest-first + selfhost bundle profile, `--baseline`, `tools/taskgate.py` one-command per-task gate with Markdown/JSON summary; T437b compiler `--dep-file` + selfhost bundle regeneration (depends T452, T437a; locks compiler/driver, compiler/source, tests/selfhost); T437 superseded, no dependants | ADR-0041 §6 |
| 2026-11-13 | Architect inbox 1 (gates T421/T422/T430/T437a/T452): baseline 72 -> 90 ids (87 minus the 15 removed by T430, +18, each proven identical at HEAD; ADR-0041 §3): `selfhost/drop` d10-d12 -> T435; `interp_opt/diff_mir_b`, `own_mir_verify/diff_drop_b` -> T441; `obj_link_driver` diff/smoke -> T442; 7 p18/p19/p20 oracle tests + `run/lsp_vfs` (`undiagnosed:maybe-timeout`, loaded-machine timeout policy) -> T440; `encode/encode.test`, `link/link.test` (snapshot C test build, clang -Werror) -> T438; gatecheck self-test -> T439. New P11 tasks: T438-T443 (baseline/test infra, priority 18-20), T444-T449, T422a, T422b (compiler bugs FU-1..6 of T421, FU-A..K of T422, grouped by root cause, priority 21-24), T421a (std/async waker races, vtable, detached outputs), T422c (SPEC-34 API shape after the fixes); T311 depends on all. P12: T481 native saturating u8..i64 (T453 now depends on T452 + T481 and removes `native-after: T453`), T482 O1 neg_carry miscompile investigation, T483 `AX_CONST_SHIFT_RANGE` + MIN literals (SPEC-03 AXS-SEM-037 amended), T484 -O1 bit-intrinsic folding; T312 depends on them. P13: T536 async task panic capture via catch_unwind after T523; T313 depends on it. T437b gains G2; axiom-qa.md/axiom-testing get the T437a harness follow-up, G1 rule, `--no-cache` full run | ADR-0042 |
| 2026-11-17 | Selfhost bundles regenerated by the harness, not by tasks (owner decision 2026-11-17): the 154 files written by `tests/selfhost/**/gen_*.py` (manifest `tests/selfhost/generated-files.txt`) are regenerated by `taskctl snapshot` inside the task snapshot (~70 s at `-j 3`; the gate tests exactly the bundles to be committed) and by `taskctl accept` on the current HEAD + change set (plus every generator in `--check` mode), staged in the task's one commit; accept exits 5 REGATE when a bundle it would commit was never tested (HEAD moved and the change sets meet in it, or sources changed after the gate; gate record `_workspaces/locks/snap-<ID>.json`). Scheduling: the whole-tree `tests/selfhost` lock removed from 40 todo tasks (T058, T422a, T422b, T423, T426, T445-T449, T453, T454, T457-T461, T464-T467, T470-T473, T476-T478, T481a, T482-T484, T501, T507, T512, T517, T522, T551, T562, T571; compatible pairs among them 0 -> 392 of 780); real file locks kept, so the near-term queue is now bounded by `compiler/types/typeck.ax`, `compiler/mir/builder.ax` and `compiler/lir/builder.ax`; harness_check refuses a new whole-tree `tests/selfhost` lock | owner decision 2026-11-17; `_workspaces/reports/harness-selfhost-unlock.md` |
| 2026-11-17 | Compile-time work of E15.7 (P15) pulled forward to P12 at priority 15, ahead of the P12 queue (owner request: shorten test/QA without lowering quality): T485 `own` pass superlinear (141 s of a 464 s `axiomc2 build` of `tests/selfhost/backend/qa_backend_unit.ax`) and T486 `build` phase (286 s); selfhost ids are 9.2 h of the 10.6 h serial suite. Quality guard: compiler output byte-identical before/after on the selfhost bundles and the run corpus. A later merge of selfhost bundles with identical module lists (proposed in the harness report) depends on both | owner request 2026-11-17 |
| 2026-11-17 | Unblock T444 (architect): cyclic ADT type graphs are legal (INV-SEM-008) — T444 gains `compiler/traits/mono.ax` in `locks:` (shell-first, args-decided substitution in `subst_ty_self`/`subst_ty_adt`/`subst_ty_enum_or_closure`) and drops its whole-tree `tests/selfhost` lock; bootstrap time bomb: axiom0 and axiomc number user/std/extern symbols from 1/10000/30000 and the axiomc bundle has > 30000 user symbols (12 symbols of headroom before stage 1 fails with `AX_TYPE_NOT_CALLABLE`) → T164 AX0-FIX-10 single symbol-id counter in both compilers (priority 0, P10; INV-BOOT-005), T444 depends on it; follow-ups from the T444 report: T444a mixed-size tuple-variant payload offsets (P11, 22), T444b two-binding pattern use-after-move (P11, 23, after T445), T444c build_axiomc/bootstrap reuse by content hash (P11, 11), T165 axiomc1 `run --interp` segfault investigation (P10, 60, after T164) | ADR-0043 |
| 2026-11-19 | Unblock T491 (architect): stage-1 axiomc1 crash (0xC0000005 on const evaluation; `axiomc_e2e.test`, `scalar_const.ax`) is a silent miscompile in the frozen axiom0 — `driver/build_native/build.c` keeps fixed unchecked `bb_offsets[1024]`/`fixups[1024]`, and axiomc `exec_assign_binop` has 1076 branch fixups; new P10 task T166 AX0-FIX-11 (priority 0, no dependency, owner axiom-backend, opus/opus): size both from the function, bounds-check targets, audit every fixed buffer in `build_native/`, regression tests >1024 and >4096 jumps, fixed point from the rebuilt axiom0, baseline id `selfhost/obj_link_driver/axiomc_e2e.test` (now owned by T166) removed. Options rejected: splitting `exec_assign_binop` in `compiler/` (hides a defect that recurs on the next large function); raising the constant (still unchecked). T491 needs no code change -> superseded by T166; T165 (axiomc1 `run --interp` segfault, likely the same defect) now depends on T166 | R3 axiom0 freeze; `_workspaces/reports/unblock-T491.md` |
| 2026-11-21 | T455 gate (architect): four defects/gaps found by the integer conformance suite become P12 fix tasks, all depending on T455 so their xfail tests exist — T496 (128-bit index bounds check aliases `a[2^64+1]` to `a[1]`; priority 22), T497 (`AX_TYPE_INDEX_NOT_INT` 2014 undefined), T498 (`[N]T` of Copy is Copy; builder emitted MOVE), T499 (unary `~` promotes its operand first in a widening tree). ADR-0044; SPEC-40 AXS-INT-052 rule 4 / 053, SPEC-10 AXS-OWN-003 amended; no scope change (E12.1 integer model) |
| 2026-11-21 | Follow-up triage (architect, triage-2026-11-21): seven pre-existing defects recorded in the T453/T454/T496/T497/T498/T499/T422b reports become P12 fix tasks — T498a (native 3/5/6/7-byte aggregates loaded/stored with a widened access clobber the next field, silent miscompile; axiom-backend, opus, priority 2, after T498), T499a (tuple expression naming a variable: AX_NAME_UNRESOLVED or compiler stack overflow; axiom-frontend, opus, priority 6), T498b (own/init resolves `hs[i].f` as `hs.f` and moves on COPY; axiom-semantics, opus, priority 8, after T498), T453a (native `print_int` of u64 >= 2^63 prints negative; axiom-backend, sonnet, priority 9), T496a (inclusive sub-range `s[a..=b]` drops `b`; ADR-0045 fixes the meaning and the overflow-free bound check; priority 12, after T498 which holds `compiler/mir/builder.ax`), T498c (interpreter truncates by-value values > 256 bytes; priority 15), T497a (`diag/format.ax` renders AX_ASYNC_* as `<unknown>`; single name table; priority 40). Spec texts corrected directly: `spec/diagnostics.md` §11 rows for AX_CONST_SHIFT_RANGE (id 168, T483) and AX_TYPE_INDEX_NOT_INT (id 169, display 2014, T497); SPEC-40 stale `xfail until T496/T499` notes; ADR-0044 repro-file citation. No phase or epic scope change. |
| 2026-11-21 | T423 follow-up triage (architect, triage-t423; ADR-0046, ADR-0047): seven P11 fix tasks, all in the P11 gate T311 `depends` — T423a `drop_in_place<T>` drop glue for closures/tuples/glue-only types (semantics, priority 30), T423b native fiber panic containment (stdlib; `fiber_panic_contained` carries `native-after: T423b`, priority 40), T423c generic call inference inside closure bodies (semantics, 45), T423d impl-level generic in a method bound + restore `Fiber.new<F: FnOnce<R>>` (frontend, 45), T423e self-entry placeholder keyed by identity, not name (semantics, 50), T423f `build_axiomc.py` seeded fallback to the full chain (qa, 35), T445a match/if-let/while-let bindings dropped at the end of the arm (semantics, 25; new SPEC-12 AXS-DROP-009). Tracked `xfail: <open fix task>` for compiler-bug repros found outside the compiler area codified (ADR-0046 D1; axiom-testing, axiom-qa); SPEC-34 §5 records T423's accepted deviations and the suspended-fiber destroy rule (AXS-EXEC-053.2/.3, 054 notes, 055.4/.5). Phase scope unchanged. |
| 2026-11-22 | P0 fix (architect, p0-slice-iter-move): `ui/slice/iter_move.ax` and `ui/slice/qa_slice_iter_move.ax` fail from T498 (9f31ed56; regression check in `_workspaces/reports/T499a-qa.md`) because `[N]u8` is now Copy (ADR-0044 §3) and `consume(arr)` no longer moves the view's owner — a stale expectation, not a compiler regression. New P12 task T498d (axiom-qa, sonnet, priority 0, no dependency): both tests move a non-Copy array so `AX_CAP_OUTLIVES_OWNER` (AXS-CAP-004) stays exercised, plus a positive run test for the Copy-array case; SPEC-10 AXS-OWN-003 drops the stale "xfail until T498" note. Phase scope unchanged. |
| 2026-11-22 | Follow-up triage (architect, triage-1122; ADR-0048): P12 fix/hygiene tasks — T498e (a write through an index of a moved array re-initialised the whole array; ownership soundness, SPEC-10 AXS-OWN-006 clarified; semantics, opus, priority 10), T498f (index assignment into an immutable `let` binding accepted + binary-operand spans; priority 14), T498g (`ptr_copy*<T>` with an array `T` copies one element, std `swap` on arrays wrong in interp and native; priority 11), T499b (tuple-pattern exhaustiveness false positives; priority 18), T423h (driver loads std modules on demand from `use std.…` and adds the `std.sys.windows` host providers for native builds as ADR-0002 §3 requires — `__ax_host_exit` was undefined; frontend, opus, priority 25), T498h (large by-value aggregate arguments copied ~4 times; the 256 KiB stack overflow itself is by-spec per ADR-0003; priority 60), T453b (`inspect --emit=mc` through the object encoder; priority 50), T496b (`a..=` diagnosed in the parser, `str[a..=b]` tests; priority 48), T423g (smoke pools for `tools`/`build_native`, taskgate runs `--smoke --check`; priority 45), T494a (perf scaling ratios min-of-3; priority 46). T312 depends on T498e/T498f/T498g/T499b/T423h. P13 (E13.1/E13.5): T537 process-wide `static`/`static mut` storage (no task delivered it; T501/T526/T554 now depend on it), T538 native panic hook slot replacing the ExitProcess IAT/ILT hooks of fiber/thread containment (user exit 101 no longer mistaken for a panic; T523 depends on it); T313 depends on both. No requirement dropped. | ADR-0048 |
| 2026-11-22 | Unblock T499b (architect, unblock-T499b): the live match exhaustiveness checker is a duplicate copy in `compiler/types/typeck.ax`, so T499b now owns `typeck.ax` too and depends on T498g (which holds it); it applies its prepared 5-line patch after T498g is accepted. Stale `xfail:` of `tests/std/num/static_dispatch_xfail.ax` (XPASS since T448) folded into T499b. New T499c (P12, semantics, opus, priority 25): one exhaustiveness checker in `exhaust.ax` for every scrutinee, delete typeck's copy, close the bare-enum refutable-payload gap; T312 depends on it. No requirement dropped. | — |
| 2026-11-24 | Unblock T458 (architect, unblock-T458; ADR-0049): float intrinsics were evaluated in the oracle but registered nowhere and lowered natively by no task. New P12 tasks T458a (register `to_bits`/`from_bits`/`sqrt`/`abs`/`copysign` with oracle + native together; semantics, opus, priority 149; depends T458, T459, T501; also native catch-up of the T458 tests) and T458b (float `const`/`static` items, `f32.`/`f64.` path heads, associated constants on primitives; semantics, opus, priority 149; depends T458, T459, T501). T458's intrinsic acceptance narrowed to a committed kernel unit test. The ten derived operations (`floor` … `mul_add`) are pure Axiom in T460, which now depends on T458a + T458b; T461 re-exports them. T462/T312 depend on T458a/T458b. T480 depends += T458, T458a, T460, T466 (f16 oracle, bit intrinsics, std.core.float, std.simd). REQ-SIMD-272 mapped to T458 + T460, REQ-SIMD-106 to T450 + T458a; no requirement dropped. | — |
| 2026-11-25 | T428 follow-up triage (architect, triage-2026-11-25-T428; ADR-0050): six P11 fix tasks for the E11.6 suite findings F1–F8, all in the P11 gate T311 `depends` — T428a address-observable `async fn` locals live in place across `.await` (F1, spec violation of SPEC-35 AXS-AIO-012; semantics, opus, priority 15), T428b awaited operand dropped on completion (F5; semantics, opus), T428c oracle TCP listener backlog/accept queue (F2; semantics, sonnet), T428d Send checks honour generic bounds and agree between interp and native, `SleepFuture` is `Send` (F3+F7; semantics, opus), T428e multi-worker Executor/reactor counter race and I/O starvation (F4+F6; stdlib, sonnet), T428f `Timeout` registers its deadline timer (F8; stdlib, sonnet). T449b priority 120 -> 25 (T428d–f wait on it). SPEC-33 AXS-ASY-005 item 4 and AXS-ASY-043 item 7 added | ADR-0050 |
| 2026-11-26 | Unblock T428m (architect, unblock-T428m): the resolver fix and its intended fallout must land in one commit (the stage-2 build is broken without `compiler/interp/frame.ax`'s missing `InterpAlloc` import), so T428m's `locks:` widened to the 15 fallout files (frame.ax, 4 goldens, 2 ui tests, 8 selfhost `.ax.in` templates) and its scope gained a fallout round (item 6); no new ADR (TYPE A, AXS-GRM-080 applied as written). Baseline admitted: `link/dll/gnu_ld_run.test` (fix task new T423j, P12: GNU ld oracle misses `__ax_host_aio_close/cancel` for the T428a async tests) and `ui/security_profiles/forbid_unsafe_constructs_neg.ax` (T540 scope item 4, same `@at` pinned-static cause). Follow-ups: T545 (P13, T543-qa F1/F2 latent UB-04 in 7 probe templates), T428p (P11, `>>` split after `view<..>` in generic lists, AXS-GRM-057), T428q (P11, `Option<never>` gives AX_TYPE_UNKNOWN, AXS-SEM-015; depends T428m). "`Vec` not in a package's prelude" is by design (prelude kept small, 0141 §XXII.41; SPEC-33 AXS-ASY-015): no task. | — |
| 2026-11-30 | QA follow-up triage (architect, triage-2026-11-30-followups): baseline admits `selfhost/stage1/stage1_bootstrap.test` (axiom0 frozen vs axiomc parity on `tests/ui/resolve/ui_tests.ax` since T428m) -> fix T548 (P13, parity oracle skips files whose `//~` expectations axiom0 fails); T549 (P13, optir verifier bounds + probe typed loads, T545-qa F1/F2); P11 T428r (interp Str pointer to host intrinsics, std.io/env in interp), T428s (oracle infinite `aio_wait` blocks or reports deadlock; decision in the task), T428t (oracle `CANCEL_DROP` event, AXS-ASY-050), T428u (`vec_with_capacity<S>` bare `Vec`), T428v (std.fs import collision), T428w (false `AX_TYPE_UNREACHABLE` after match) — all six in T311 `depends`; tooling T449d (taskgate failure kind + tail, interp->async affected map), T449e (build_axiomc Debug axiom0 with Release manifest). Spec: ADR-0050 Addendum A (T428h async drop-flag layout), SPEC-33 AXS-ASY-044 cross-reference, SPEC-34 AXS-EXEC-012 item 4 (T428e reactor fairness) | ADR-0050 |
| 2026-12-02 | Unblock T505 (architect, unblock-T505): native `@addr(<non-literal>) fn` placement was deferred by T504 and fails the REQ-OWNER-008 differential test, so new P13 prerequisites T504a (backend, sonnet, priority 152: constant-expression and dynamic `fn_addr`/`static_addr`-relative fn placement via a runtime address slot + trampoline, AXS-UNS-023(c)/024/025) and T501a (semantics, opus, priority 152: safe fn -> `unsafe fn` pointer coercion and converse `AX_TYPE_MISMATCH` per AXS-UNS-004 rule 3, `AX_UNSAFE_MISALIGNED_AT` / `AX_UNSAFE_INVALID_AT_LAYOUT` per AXS-UNS-024 rule 3, `static_addr` accepted in `@addr` fn expressions) join T505's `depends`; T505 certifies REQ-OWNER-008 without `xfail:` after both land. No ADR (TYPE A: SPEC-50 already specifies every rule). |
| 2026-12-02 | Unblock T311 (architect, unblock-T311): the P11 gate certified every P11 epic but its Tier-2 full run failed `link/dll/gnu_ld_run.test` — 7 programs added by T504 misbehave when the `.obj` is linked by GNU ld (B1: `__imp_<fn>` references to program-defined `extern "C"` callbacks; B2: dynamic `@addr(base + off)` programs crash). New P13 fix task T504b (axiom-backend, sonnet, priority 0 = runs alone: a regression committed on main that fails every full run and the P11/P13 gates; separate from T504a, which is the self-linked non-literal `@addr fn` defect) joins T311's `depends`; the re-gate runs the complete suite including `tests/selfhost/**`. New P11 tooling task T449f (axiom-qa, priority 40) widens the `compiler/interp` row of `tools/affected_map.txt` to `tests/conformance/p11` and `tests/run/unsafe` (T542's UB-06 detector change escaped its gate); T311 does not depend on it. No ADR (TYPE A). |
| 2026-12-03 | P11 gate review (architect, T311-qa round 0): follow-up tasks filed — P12: T493a (`perf/own_scaling` robust to host load; failed 8.13 > 8.00 under load in the T311 Tier-2 run), T464a (shuffle selector as `const` array, T464-QA F1), T454a (empty `@derive(Copy)` struct moved) and T454b (several impls of one generic trait for one Self — silent miscompile — plus integer `into()`/`try_into()`); T454a/T454b own the `std/num/*_xfail` repros whose `xfail: T454` names a done task (ADR-0046 D1); P13: T548a (`stage1_oracle.py` inner 300 s timeout follows `--timeout-scale`), T501b (oracle bind-point check for item-scope dynamic `@addr` statics, T501a-QA N1), T501c (recursive `@addr`/`@at` layout check, T501a-QA N2), T504c (`extern "C" fn` value in a static initialiser self-links; shadow-aliasing comment, T504b-QA N1/N2). T312 depends += T493a, T464a, T454a, T454b; T313 depends += T548a, T501b, T501c, T504c. T472 locks += `tests/mir/simd_interp`, `tests/opt/simd_const` (remove T465 `native-after: T472` markers) | ADR-0053 |
| 2026-12-03 | Unblock T454a (architect, unblock-T454a): root cause is drop elaboration (`compiler/mir/drop.ax` `mir_type_needs_drop_cached` applied the fieldless-struct needs-drop rule before the Copy check), not typeck/traits/own; T454a rescoped — paths += `tests/std/num/empty_copy.ax` (renamed repro), `tests/std/num/empty_no_copy_moved.ax`; locks = `compiler/mir/drop.ax`, `tests/std/num/gen_num.py`, `std/core/convert.ax` (generated by gen_num.py; stale comment); negative test expects `AX_MOVE_USE_AFTER_MOVE` (ownership pass fires before the verifier). New P12 follow-up T454c (axiom-semantics, opus): reject `@derive(Copy)` + lang `impl Drop` with `AX_DERIVE_UNSUPPORTED_ITEM` (SPEC-61 AXS-RFL-021; owner column in `spec/diagnostics.md`/SPEC-61 now T454c + T558); T312 depends += T454c. No ADR (TYPE A; the diagnostic already exists in SPEC-61). | — |
| 2026-12-04 | External review remediation (architect, T499e; ADR-0054): new cross-cutting epic E12.6 Engineering hygiene. P12 tasks: T499f public CI on GitHub Actions (`windows-latest`: `build_axiomc.py --stage 3`, Stage-2 = Stage-3 `FIXED-POINT OK`, fixed hosted subset `tests/ci-hosted.list` without `perf/**`/baseline/heavy selfhost ids, target ≤ 120 min measured by the task, timeout 240 min; release zip on `v*` tags; README badge; qa, priority 145), T499g `compiler/README.md` module map + core vs session-layer rule + session-layer headers + README status/light-clone hint (module renames rejected; stdlib, 146), T499n selfhost bundles become generated build products (`tools/gen_selfhost_bundles.py`, stamp, its own accept stages the index-only removals (`git update-index --force-remove`, selftest case), no history rewrite; accept stops staging bundles; qa, opus, 147; Revisit), T499o `examples/` wc/grep/json_fmt with interp + native run tests (stdlib, 148), monolith splits chained one at a time T499h → T499i (`typeck.ax` → `compiler/types/check/`) → T499j → T499k (`mir/builder.ax` → `compiler/mir/lower/`) → T499l (`interp.ax` → `compiler/interp/exec/`) → T499m (`pipeline.ax` → `compiler/driver/stages/`), priorities 183–188 after every current P12/P13 task, behaviour-neutral by fixed point + `tools/refactor_equiv.py`. P16: T066a Linux x86-64 hosted job (after T066), T680a qemu-user aarch64/riscv64 jobs (after T664, T680; REQ-OWNER-010). Lock rule: a task editing one of the four monolith files also locks its new sub-directory; 13 todo tasks updated. T312/T316 do not depend on E12.6. C/Rust benchmarks stay after the core tasks (owner); `LICENSE` unchanged (owner's choice, noted in `_workspaces/reports/T499e-plan.md`). No requirement dropped. | ADR-0054 |
| 2026-12-08 | Unblock T473 (architect, unblock-T473): T473 superseded by T473a (per-body target-feature mask LIR → MI, SSE4.1 forms, correct `V256` via two 128-bit halves; closes the latent `@target_feature("avx2")` V256 miscompile; depends T472, T476), T473b (AVX2/FMA3 native YMM/VEX, 32-byte frames, `VZEROUPPER`; depends T473a), T473c (`std.arch.x86_64` + MIR/interp prefetch / non-temporal / fences; owner axiom-semantics; depends T473b, T476); REQ-SIMD-009/010/093/117/172/173/255/279 remapped; T474 depends += T473a–c, T468a; T477 depends T473 → T473c; T312 depends T473 → T473a–c, += T468a. T472-gate follow-ups: T541a (P13, priority 0, axiom-semantics: T541 dedup renames every impl member so Drop impls become `Foo$drop_<id>`; `run/mangle/drop_symbols.test` and `selfhost/stage1/stage1_bootstrap.test` admitted to `_workspaces/baseline-failures.txt` against T541a; T313 depends += T541a) and T468a (P12, axiom-qa: remove stale `native-after: T472` from `tests/conformance/p12/e12_3_simd_vectors`). No requirement dropped. | ADR-0056 |
| 2026-12-08 | Owner requirement REQ-OWNER-011 (architect, plan-bootloader; owner 2026-12-08, three messages, the last one overriding: Axiom must be *capable* of building UEFI/BIOS bootloaders and OS kernels as Rust/C/Zig are; OS pieces are optional examples outside core/std; nothing blocks P23). New P16 epic E16.14, 11 tasks with suffix ids (P16 block full): core T699a (SPEC-92 spec, architect, opus), T699b (QEMU/OVMF harness `tools/qemu_boot.py` + axtest `boot` kind), T699c (`unsafe asm` privileged instructions + local labels), T699d (`.code16`/`.code32` + Abs16/Rel16 relocations, `--format bin`), T699e (`sym()`/`const()` operands + BIOS real→long-mode QEMU test), T699f (`x86_64-uefi`, `extern "efiapi"`, `.efi`, OVMF test), T699g (`--code-model kernel`, higher-half PE kernel), T699h (kernel no-SIMD `-sse`, `@save_simd`), priorities 140–145; optional examples T699i (`examples/os/uefi` bindings + kernel loader), T699j (`examples/os/x86_64` kernel helpers), T699k (`axkern` end-to-end QEMU proof), priorities 1090–1092. All depend on T313; T316/T313/T323 depend on none of them. REQ-OWNER-011 tier post-v1 (= not a P23 prerequisite; scheduled, not deferred); `covers` += T514, T528. Dropped as tasks (shown by examples/tests instead): BIOS chain-loader library, Multiboot2, Limine, SMP trampoline, framebuffer console. Traceability fix: REQ-OWNER-010 was in OWNER.md only; added to CATALOG.md with `covers` on T652, T660, T664, T668, T672, T676, T680, T684, T688, T680a and the E16.14 QEMU tasks. Notes on T654 (registry carries both targets) and T066 (kernel SysV no red zone). Tools checked: WSL Ubuntu-26.04 qemu-system-x86_64 10.2.1, OVMF 2025.11, GNU as/objdump, /dev/kvm present; grub-mkrescue/xorriso/mtools/mkfs.fat/nasm missing and not needed (vvfat ESP); no unattended sudo. No requirement dropped. | ADR-0057 |
| 2026-12-09 | Triage of T514 follow-ups (architect, triage-2026-12-09-T514): five compiler/std gaps found by T514 get tasks with suffix ids (P13 block full): T514a (priority 20, axiom-backend, opus: freestanding image emits unreachable `std.future.trace_poll` → `AX_LINK_UNDEFINED_SYMBOL '__ax_host_print'` with `ForeignBox<T, A>` + Drop `T`; breaks REQ-OWNER-011 kernel use), T514b (`@global_allocator` dispatch of `heap_alloc/realloc/free`, axiom-semantics, opus), T514c (`PanicInfo` message + `file:line:col` to `@panic_handler`, axiom-backend), T514d (returned `view`/`mut_view` rooted in `self` or one view parameter = SPEC-11 AXS-CAP-010, `fn(mut_view<T>)` verify fix, `AX_CAP_DMA_ACTIVE_CONFLICT`; axiom-semantics, opus), T514e (`std.mem` DMA re-exports, `DmaBuffer.as_mut_view`, `std.core.atomic`, host-heap modules out of `std.core`). T515 depends += T514a–T514e. SPEC-11 AXS-CAP-010 and SPEC-52 AXS-FRE-011/012/021 items added. REQ-OWNER-011 covers += T514a–e; REQ-LNK-231, REQ-FFI-005, REQ-RT-018, REQ-CAP-140/143 covers += the matching task. No requirement dropped. | ADR-0058 |
| 2026-12-09 | Triage of the T514d QA follow-ups (architect): three pre-existing view/capability soundness gaps and one diagnostics gap get suffix-id tasks (P13 block full): T514f (returned-view call-site root set for generic instances and fn values — every view argument is a root, receiver heuristic removed; axiom-semantics, opus), T514g (closures returning views keep argument and captured owners borrowed; depends T514f; axiom-semantics, opus), T514h (direct read/write of an owner while an overlapping `view`/`mut_view` is live, new SPEC-11 AXS-CAP-011; axiom-semantics, opus), T514i (`axiomc explain` entry for `AX_CAP_DMA_ACTIVE_CONFLICT`, registry count 39 → 40 and three probe pins; axiom-frontend, sonnet). SPEC-11 AXS-CAP-010 gains the call-site root set, AXS-CAP-011 added, test-matrix rows; `spec/diagnostics.md` CONFLICT_MUT/READ descriptions cover owner access. T515 depends += T514f–T514i. Covers: REQ-CAP-015/019/026/031/032/034/035/145/146 += the matching task; REQ-CAP-140/143 += T514i. No requirement dropped. | ADR-0059 |
| 2026-12-09 | Triage of the T473b / T514a / T514b follow-ups (architect, triage-2026-12-09-T473b-T514a-T514b): T473d (P12, axiom-backend, opus: over-aligned x64 frames per SPEC-43 AXS-SBE-021 rule 1 — `and rsp, -A` prologue / RSP restore epilogue in `encode.ax`, aligned base for objects with align > 16, aligned VMOVDQA/VMOVAPS for V256 slots; T473c depends += T473d so aligned / non-temporal 256-bit stores come after it); T472a (P12, axiom-semantics, opus: vector `simd_fma` without `fma` was MULPD + ADDPD (native "unfused" vs oracle "fused", AXS-FLT-014) — MIR-level per-lane lowering to the exact `std.core.float` routines, frame.ax fallback removed); T514j (P13, axiom-frontend, opus: on-demand std loader scans code tokens / `use` items instead of raw text so comments cannot change loaded modules and symbol numbering; emission marker accepts only function constants; T514a QA layout variants tightened); T514k (P13, axiom-stdlib, sonnet: `std.alloc.box` signatures use `Box<T>` so `box_new<T>` runs `T`'s Drop and accepts an explicit type argument); T449g (P11 tooling, axiom-qa, sonnet: taskgate JSON lists SKIP ids with reasons). T312 depends += T472a, T473d; T515 depends += T514j, T514k. Covers: REQ-SIMD-040/191 += T473d, REQ-SIMD-110/188 += T472a, REQ-LNK-679, REQ-DRV-012 += T514j, REQ-FFI-005, REQ-RES-170 += T514k. Not filed: T473b QA follow-up 4 (skip VZEROUPPER before calls to known-AVX callees; optimisation, after core). No requirement dropped. | ADR-0060 |
| 2026-12-10 | Triage of the T514f / T472a / T514b / fullrun-10 follow-ups (architect, triage-2026-12-10-T514f-T472a): SPEC-11 AXS-CAP-010 and ADR-0059 amended — A1 (generic fn item root set = declared root + every parameter whose declared type mentions a type parameter and whose instance type has a view, both sides, regardless of return type; as implemented by T514f), A2 (no root is ever dropped: slot overflow widens), A3 (projected destinations weak-update the base local; multi-view aggregates hold every operand's capability), method values noted under D1 rule 3 (unsupported, no requirement, no task). New suffix-id tasks (P11/P12/P13 blocks full): T514l (P13, axiom-semantics, opus: A3 — `h.v = f(view(y))` never rooted, aggregates keep only the last capability; depends T514g, T514h), T472b (P12, axiom-backend, sonnet: x64 machine-IR verifier failure → `AX_ICE_INTERNAL` with the verifier message, no artifact), T472c (P12, axiom-semantics, sonnet: inliner target-feature legality, SPEC-44 AXS-CPU-013, never implemented by T476), T426a (P11, axiom-stdlib, sonnet: `std/async/reactor` iocp/timer tests deterministic under load — shared `build/*.bin` files across concurrent modes, 500 ms lead race). T312 depends += T472b, T472c; T515 depends += T514l. Fixed directly: `tools/affected_map.txt` `compiler/own` row selects `tests/ui/cap*`, `tests/run/cap*`, `tests/ui/closure`; e18_6 oracle's 100 ms wall-clock bound (timed only the oracle's own file reads) retired for the deterministic byte-identity check; stale f32-fallback comment in `avx2_fma.ax`. Covers: REQ-CAP-019/026/145 += T514l, REQ-LNK-3423, REQ-TOOL-045 += T472b, REQ-SIMD-011/051/218 += T472c, REQ-ASY-153/158 += T426a. No requirement dropped. | ADR-0059 |
| 2026-12-10 | Triage of the T514g / T426a / T473d QA follow-ups and the T514c report (architect, triage-2026-12-10-T514g): T514m (P13, axiom-semantics, opus, priority 10, depends T514c: runtime miscompile at HEAD, where a nested closure re-capturing an enclosing capture gets `&_v` instead of `&(*_v)`; the outer capture mode includes nested uses per SPEC-71 AXS-ESC-012; the T514g `cap_ref_is_reborrow`/`cap_ref_is_mut_recapture` workarounds are removed); ADR-0059 amendment A4 + SPEC-11 paragraph (views stored through a `mut_view` argument: write-back weak update + transitivity) with T514n (opus, after T514l); T514o (loop-body closure capability liveness false positive, opus); T514p (PanicInfo location for sub-MIR panics, axiom-backend, low priority); T473e (taskgate live progress, axiom-qa, sonnet; selfhost-last rejected because it conflicts with longest-first scheduling); T473f (`opt/const_fold_run.ax` exact exit, fixture goldens). Owner moves while a view is live are folded into T514h. Direct fixes: `tools/affected_map.txt` (closure test dirs on the own/mir/types rows), stage1_bootstrap load-tolerant budget, `fuzz/qa_seed_test.ax` exact exit. No requirement dropped. | ADR-0059 |
| 2026-12-11 | Unblock T514h (architect, unblock-T514h): adopted two-phase activation for temporary call-argument `mut_view`s (SPEC-11 AXS-CAP-011, ADR-0061) — an unnamed `MIR_LOCAL_TEMP` initialized by `MIR_RVALUE_REF` (`mut_view`, not `CAP_VK_RETURNED`) whose sole use is as a direct argument of a single `Call` terminator is reserved until the call executes, allowing direct owner READs in later arguments of the same call (all 84 self-host sites under `compiler/`) while keeping WRITEs (`AX_CAP_CONFLICT_MUT`), MOVEs/drops (`AX_CAP_OUTLIVES_OWNER`), named `let` bindings, and returned-view temporaries rejected. T514h unblocked directly with no prerequisite fix task; no requirement dropped. | ADR-0061 |
| 2026-12-17 | Unblock T554 (architect, unblock-T554): T554 rescoped to what round 0 delivered (comptime tables, nested structs/enums/`Str`, `.rdata`/`.data`/`.bss` placement oracle, static address identity, no comptime VM in the image; 16 tests in `tests/run/comptime_native`) plus one oracle-first gap test carrying `native-after: T583`. New T583 (P14, axiom-backend, opus): `view<[T]>`/`view<T>` fields in lifted `const`/`static` aggregates get `Addr64` relocations to the target item or an anonymous `.rdata` blob, and `view(STATIC_ITEM)` in initializers is accepted (SPEC-60 AXS-CTM-011 rule 1 item 3, AXS-CTM-034; TYPE A, no ADR) in `compiler/backend/session.ax`, `compiler/driver/pipeline.ax`, `compiler/interp_opt/session.ax`. T314, T555, T573 depend += T583. Not filed: skipping emission of unreferenced user `comptime fn` bodies (dead code, SPEC-60 "may"). Covers: REQ-CORE-2193/2305/2310/2339/2340 += T583. No requirement dropped. | - |
