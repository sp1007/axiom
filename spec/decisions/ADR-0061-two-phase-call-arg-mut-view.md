# ADR-0061 — Two-phase activation for temporary call-argument `mut_view`s

Status: accepted (2026-12-11, architect, unblock of T514h). Class: TYPE B (soundness-preserving refinement of
SPEC-11 AXS-CAP-011 / ADR-0059 D3; no new syntax, no unsafe aliasing). Revisit: no.

## Tóm tắt

Khi triển khai T514h (cấm đọc/ghi trực tiếp owner trong khi `view`/`mut_view` chồng vùng còn sống,
SPEC-11 AXS-CAP-011), bước tự biên dịch `axiomc` bị chặn ở **84 chỗ gọi** trên 15 file trong `compiler/`
có cùng dạng tự nhiên `f(mut_view(*b), …, b.field …)` (ví dụ `fl_put(mut_view(*b), b.n, carry as u32)`).
Vì đối số được đánh giá từ trái sang phải, bản tạm `mut_view(*b)` đã tồn tại khi đối số sau đọc `b.n`, nên
luật một-pha thuần túy báo `AX_CAP_CONFLICT_READ` dù bản tạm đó chưa hề được dùng trước khi hàm `f` chạy.
Quyết định: chọn phương án **(a) kích hoạt hai pha (two-phase activation)** cho `mut_view` tạm truyền làm đối
số hàm — một `mut_view` nằm trong biến tạm vô danh (`MIR_LOCAL_TEMP`) tạo bởi `MIR_RVALUE_REF` và chỉ có
duy nhất một lần dùng làm đối số trực tiếp của một lệnh gọi `Call` (không sống sau lệnh gọi) ở trạng thái
**đặt chỗ (reserved)** từ lúc tạo đến lúc lệnh gọi thực thi. Trong pha đặt chỗ, nó hành xử như `view` chia
sẻ đối với truy cập trực tiếp vào owner: **READ** trực tiếp owner ở các đối số sau được phép; **WRITE**
(`AX_CAP_CONFLICT_MUT`), **MOVE**/drop (`AX_CAP_OUTLIVES_OWNER`), và tạo thêm `mut_view`/`view` xung đột
theo AXS-CAP-003 vẫn bị từ chối. Biến cục bộ có tên (`let m = mut_view(a)`), view trả về từ hàm
(`CAP_VK_RETURNED`), và biến tạm dùng ngoài vai trò đối số gọi duy nhất không được đặt chỗ. Phương án (b)
(sửa tay 84 chỗ gọi) bị bác vì không tăng an toàn bộ nhớ mà phá vỡ cách viết tự nhiên của Axiom.

## Context

T514h implements SPEC-11 AXS-CAP-011 (ADR-0059 D3): direct READ of an owner while an overlapping `mut_view`
is live is `AX_CAP_CONFLICT_READ`, direct WRITE while any overlapping `view`/`mut_view` is live is
`AX_CAP_CONFLICT_MUT`, and MOVE/drop is `AX_CAP_OUTLIVES_OWNER`.

All unit and conformance tests written for T514h pass, and all 30 false-positive `AX_CAP_CONFLICT_MUT` sites
were eliminated by checking statement/call destinations against post-statement liveness and ignoring capabilities
behind a dereference not crossed by the access (`_workspaces/reports/T514h-report.md`). However, the self-host
build (`build_axiomc.py`) fails at seeded stage B on **84 call sites** across 15 files under `compiler/`
(`lex/token.ax`, `resolve/resolver.ax`, `types/typeck.ax`, `types/check/items.ax`, `mir/builder.ax`,
`own/move.ax`, `interp/value.ax`, `interp/frame.ax`, `interp/interp.ax`, `lir/builder.ax`, `obj/coff.ax`,
`obj/writer.ax`, `link/import.ax`, `link/linker.ax`, `driver/opts.ax`, `driver/pipeline.ax`).

Every single one of the 84 sites has the same shape:
```axiom
fl_put(mut_view(*b), b.n, carry as u32);
finish_jmp_bb(mut_view(*b), b.cur_bb, next_bb as u32);
eval_call(mut_view(*ctx), ctx.main_fn, 0 as *mut InterpValue, 0, mut_view(ret));
```
Arguments are evaluated left-to-right. The temporary `_t1 = mut_view(*b)` is created before `b.n` is read,
and its sole use is as an argument to the call terminator. No mutation through `_t1` can occur before the
call executes.

## Options

- **(a) Two-phase activation for temporary call-argument `mut_view`s (chosen).**
  A temporary `mut_view` created directly as a call argument is *reserved* from its creation until the call
  executes, and *activates* at the call. While reserved, direct owner READs in later arguments of the same
  call are allowed; owner WRITEs, MOVEs/drops, and conflicting `view`/`mut_view` creations remain rejected.
  - **Pros**: 100% memory-safe and sound (same invariant as Rust RFC 2025 two-phase borrows); preserves
    idiomatic Axiom call style (`f(mut_view(*b), b.n)` and method calls `v.push(v.len())`); zero churn across
    15 compiler files; small localized implementation in `compiler/own/cap.ax` inside T514h's existing paths;
    unblocks T514h immediately without conflicting with parallel tasks (`T514j`, `T514k`).
  - **Cons**: Slight extra specification and implementation rule in `compiler/own/cap.ax` (~30 lines).

- **(b) Keep AXS-CAP-011 strictly single-phase and file a fix task for all 84 sites (rejected).**
  Rewrite every site into `let n = b.n; fl_put(mut_view(*b), n, carry as u32)`.
  - **Pros**: Zero exception to AXS-CAP-011.
  - **Cons**: None of the 84 sites is a real aliasing hazard; forces noisy temporary-hoisting boilerplate across
    `compiler/`, `std/`, and all future user code (including method calls like `v.push(v.len())`); touches 15
    files including `compiler/driver/pipeline.ax` (currently owned by parallel task T514j).

- **(c) General two-phase borrows for named locals as well (rejected).**
  Allow `let m = mut_view(a); let y = a; f(m)` whenever `m` is unused before `f(m)`.
  - **Pros**: Uniform for named and unnamed locals.
  - **Cons**: Makes explicit `let m = mut_view(a)` bindings behave surprisingly depending on whether `m` is
    later passed to a call vs dereferenced (`*m = 7u32`). Keeping named `let` bindings strictly active from
    creation preserves the simple mental model of AXS-CAP-009/011.

## Decision

Amend **SPEC-11 AXS-CAP-011** (ADR-0059 D3) with **two-phase activation for temporary call-argument
`mut_view`s**:

1. **Reservation eligibility.** A `mut_view` capability held by a local `h` is in the **reserved** state from
   its creation until its **activation** at a `Call` terminator iff all of the following hold:
   - `h` is an unnamed compiler temporary (`MIR_LOCAL_TEMP`, not a user-named `let` binding);
   - `h` is initialized by a direct `mut_view` borrow (`MIR_RVALUE_REF` with `MIR_BORROW_MUT`), **not** a
     returned view (`CAP_VK_RETURNED`);
   - `h` has **exactly one** use in the entire MIR body, and that use is as a direct argument of a single
     `Call` terminator (never dereferenced, copied elsewhere, stored in an aggregate/closure, or passed twice);
   - `h` is not live after that `Call` terminator.

2. **Semantics during reservation (before the call executes).**
   - A direct **READ** (`CAP_ACC_READ`) of the owner place or a projection of it is **allowed** — including in
     later argument expressions of the same call (whether in the same basic block, across control flow such as
     `if`/`match` or helper calls inside those argument expressions, or as a direct `Copy` argument in the
     `Call` terminator itself).
   - A direct **WRITE** (`CAP_ACC_WRITE`) to an overlapping region is **rejected** (`AX_CAP_CONFLICT_MUT`).
   - A **MOVE** (`CAP_ACC_MOVE`) or drop of an overlapping region is **rejected** (`AX_CAP_OUTLIVES_OWNER`).
   - Creating another `mut_view` or passing an overlapping `view` into the same call remains **rejected** by
     AXS-CAP-003 (`AX_CAP_CONFLICT_MUT` / `AX_CAP_CONFLICT_READ`).

3. **Activation and non-eligible cases.**
   - At the `Call` terminator, the temporary `mut_view` activates as an exclusive capability for the callee.
     If the call returns a view rooted in it (AXS-CAP-010), the returned value holds a normal active
     `CAP_VK_RETURNED` capability (not reserved), so subsequent direct owner reads conflict (`AX_CAP_CONFLICT_READ`).
   - Named `let` bindings (`let m = mut_view(a); let y = a; f(m)` or `let m = mut_view(a); let y = a; *m = 7u32`)
     are never reserved and remain `AX_CAP_CONFLICT_READ`.
   - Returned-view temporaries (`g(first(mut_view(a)), a.x)`) are never reserved and remain `AX_CAP_CONFLICT_READ`.

4. **Soundness argument.** Between `h = mut_view(place)` and entry into the callee, `h` is never dereferenced,
   copied, or escaped, so no write can happen through `h`. Because writes, moves, drops, and overlapping
   `mut_view`s on the owner are still rejected during reservation, the owner's memory is immutable throughout
   argument evaluation. Every direct owner read in later arguments therefore completes strictly before the
   callee's exclusive access starts.

## Consequences

- **SPEC-11**: `AXS-CAP-011` gains the two-phase call-argument activation paragraph and test-matrix rows
  (positive `f(mut_view(a), a)` / `f(mut_view(*b), b.n)`; negative write-in-later-arg `AX_CAP_CONFLICT_MUT`,
  move-in-later-arg `AX_CAP_OUTLIVES_OWNER`, named-local `let m = mut_view(a); let y = a; f(m)`
  `AX_CAP_CONFLICT_READ`).
- **T514h**: unblocked immediately with no prerequisite fix task; scope and acceptance updated to implement
  two-phase reservation in `compiler/own/cap.ax` and replace the negative `arg_read_after_mut_view_arg.ax`
  expectation with positive + negative two-phase tests (including named-local, write-in-arg, move-in-arg,
  and returned-view cases). Partial work in `_workspaces/patches/T514h-own.patch` and `T514h-tests.tar` can
  be applied and extended directly.
- **Self-host compiler (`compiler/`)**: all 84 sites remain valid without edits; no conflict with concurrent
  tasks T514j / T514k.

## Revisit

No. Two-phase activation for temporary call-argument `mut_view`s is standard, minimal, and sound. If a future
need arises for `v.push(v.len())` where the second argument creates an ephemeral `view(v)` that dies before
the outer call, that is a separate AXS-CAP-003 refinement (not needed by any current code or task).

## Sources

`_workspaces/reports/T514h-report.md`; `_workspaces/tasks/todo/T514h-e13-3-owner-access-while-capability-live.md`;
`spec/SPEC-11-capability.md` (AXS-CAP-003, AXS-CAP-009, AXS-CAP-010, AXS-CAP-011);
`spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md` (D3).
