# ADR-0055 — Hosted native limits of `@addr(<expr>) fn` (foreign callers and `static`/`const` initialisers)

Status: accepted (2026-12-05, architect; owner-delegated decision, task T504d). Type B
(architecture clarification and hosted bootstrap contract of SPEC-50 AXS-UNS-023(c), AXS-UNS-025,
AXS-UNS-026, AXS-UNS-027). Implementation: T504d (SPEC-50 text), T504g (retires the hosted
`static`/`const` initialiser bootstrap limit), T528 (freestanding pinned-VMA sections).

## Tóm tắt
- QA của T504a (follow-up 2) và T505 (F-2) chỉ ra hai hành vi của cơ chế đặt hàm `@addr(<expr>) fn` /
  `@at(<expr>) fn` trên bản thực thi native có hệ điều hành (`--profile hosted`, T504, T504a) chưa được ghi
  trong `SPEC-50` `AXS-UNS-023(c)` và `AXS-UNS-025` mục 2, và khác với trình thông dịch MIR (`--interp`):
  1. **Người gọi ngoại lai (`foreign callers`) nhảy vào hàm đặt trong vùng nhớ không thể chứa trampoline thực thi:**
     Trên `--profile hosted`, khi địa chỉ đích `A` thuộc vùng nhớ chưa cấp phát hoặc trang đã commit có quyền thực thi
     kiêm ghi (`RWX`), `lb_fn_install_trampoline` ghi trampoline 12 byte (`movabs rax, real_entry; jmp rax`) tại
     `[A, A + 11]`, nên cả Axiom lẫn hàm C ngoài đều gọi được qua `A`. Ngược lại, khi `[A, A + 11]` rơi vào vùng không
     thể ghi mã thực thi — `.text`/`.rdata` chỉ đọc của chính ảnh (`@addr(fn_addr(foo) + 0x100)`), trang dữ liệu
     `.data`/`.bss`/stack/heap không có quyền thực thi theo W^X/DEP (`@addr(static_addr(S) + 0x40)`), hoặc phần đuôi
     trong khối cấp phát 64 KiB của ảnh mà `VirtualAlloc` không thể commit (`T504a` F2) — compiler giữ nguyên vùng nhớ
     đó và chuyển hướng các lời gọi gián tiếp bên trong mã Axiom (`callee == A_i ? real_i : callee`). Mã ngoại lai
     (C/DLL/OS callback) không có bước chuyển hướng này nên nhảy thẳng vào `A` sẽ lỗi.
  2. **Hàm `@addr`/`@at` dùng làm giá trị trong biểu thức khởi tạo `static` hoặc `const`:** Trên HEAD, khởi tạo
     `static` giữ con trỏ hàm đã đặt (`static TBL: unsafe fn() -> i32 = h;` hoặc mảng/struct tĩnh chứa `h`) phát
     relocation COFF `RELOC_X86_64_64` trỏ tới địa chỉ `.text` thật của `h`, trong khi `--interp` trả về địa chỉ đã đặt
     `A` (`(TBL as usize) == fn_addr(h)` bằng `1` ở `--interp`, bằng `0` ở native); còn bảng hằng gộp `const`
     (`emit_const_tables`) hiện mới quét relocation chuỗi mà chưa relocate/cập nhật phần tử hàm đặt địa chỉ.
- **D1 (`AXS-UNS-026`):** Ghi nhận điểm (1) là **giới hạn kiến trúc của cơ chế `--profile hosted`**: con trỏ hàm đặt
  tại địa chỉ không thể chứa trampoline thực thi chỉ gọi được từ mã Axiom; truyền cho mã ngoại lai gọi là hành vi bất
  định (`UB-11`). Trên ảnh độc lập `--profile freestanding` / `kernel` / `system` (`E13.6`, `T528`,
  `SPEC-55 AXS-ADR-003, AXS-ADR-022..023`), thân hàm được phát thẳng vào phân đoạn ghim VMA `.at.text.<sym>` tại `A`
  nên giới hạn này không tồn tại.
- **D2 (`AXS-UNS-027`, thu hồi bởi `T504g`):** Ghi nhận điểm (2) trong `SPEC-50` (`AXS-UNS-027`) là **giới hạn
  bootstrap tạm thời của `--profile hosted`** (`BOOTSTRAP-SHORTCUT(T504g)`) và tạo task **`T504g`** trong `P13` (gắn vào
  `depends` của cổng `T313`) để relocate các ô hàm `@addr`/`@at` trong `static` và `const` qua địa chỉ đã đặt `A` lúc
  khởi động module (kèm cài đặt trampoline/bảng chuyển hướng), khôi phục đồng nhất 100% giữa `--interp` và native trước
  cổng `T313`.
- Revisit: không (D1 phản ánh ràng buộc W^X/PE tất yếu của tiến trình hosted; D2 ghi trung thực trạng thái HEAD và có
  task thu hồi `T504g` ngay trong P13).

## Context

- `_workspaces/reports/T504a-qa.md` (round 0 §7, round 1 follow-up 2) and `_workspaces/reports/T505-qa.md` (F-2) report
  two gaps between `SPEC-50` (`AXS-UNS-023(c)` and `AXS-UNS-025` rule 2) and the hosted native x86-64 implementation
  landed in `T504` and `T504a`:
  1. **Foreign callers of in-image / non-trampoline placed functions (`compiler/lir/builder.ax`):**
     - When an `@addr(E) fn f` item is evaluated as a value (`lb_fn_value`, `compiler/lir/builder.ax:2462`), hosted
       codegen evaluates `E` into `A` and calls `lb_fn_install_trampoline` (`builder.ax:2529`).
     - If `[A, A + 11]` is unmapped/reservable or already committed with execute+write protection, `lb_fixed_back` +
       `lb_query_code_ok` (`builder.ax:2494, 2571–2582`) commit the page RWX (`PAGE_EXECUTE_READWRITE`) and write the
       12-byte x86-64 trampoline `movabs rax, <real_entry>; jmp rax` at `A`. Any caller — Axiom or foreign C — jumping
       to `A` reaches `f`.
     - If `[A, A + 11]` cannot hold executable writable code — because `A` lies inside the image's own read-only
       `.text` or `.rdata` (`@addr(fn_addr(foo) + 0x100) fn`), inside a non-executable RW `.data`/`.bss`/stack/heap
       page (`@addr(static_addr(S) + 0x40) fn`, blocked by OS W^X / DEP), or inside the uncommitted tail of the image's
       own 64 KiB allocation granularity block where `VirtualAlloc` cannot commit a separate region (`T504a` F2) —
       patching `[A, A + 11]` would fault or corrupt live code/data. `lb_fn_install_trampoline` therefore leaves memory
       at `A` untouched, and `lb_redirect_placed_callee` (`builder.ax:2614`, shared per module by `T504f`) rewrites
       indirect calls inside Axiom functions (`callee == A_i ? real_i : callee`) before `CALL`.
     - Foreign code (a C function such as `qsort`, a callback table consumed by a foreign DLL, or OS callback dispatch)
       does not execute `lb_redirect_placed_callee`. Passing `A` to a foreign caller when no trampoline resides at `A`
       transfers control directly to non-executable data, mid-instruction `.text` bytes, or unmapped tail memory.
  2. **Placed `@addr`/`@at` functions in `static` and `const` initialisers (`compiler/backend/session.ax`,
     `compiler/mir/builder.ax`):**
     - In `--interp`, a function item `h` annotated with `@addr(E)` resolves through the interpreter's `addr <-> FnId`
       map to its placed address `A`, so `static TBL: unsafe fn() -> i32 = h;` satisfies `(TBL as usize) == fn_addr(h)`
       (`== A`) and `unsafe { TBL() }` invokes `h`.
     - In hosted native builds (`backend_emit_one_static_item`, `compiler/backend/session.ax:2468, 2522`), both scalar
       `TY_FN` statics and aggregate statics (`[N]fn(...)`, structs/tuples/enums with function-pointer fields scanned by
       `find_agg_reloc_locations` at `session.ax:1808`) emit a static COFF `RELOC_X86_64_64` relocation targeting
       `backend_resolve_fn_reloc_symbol` — the real `.text` symbol of `h` — and place immutable `static` items into
       read-only `.rdata` (`session.ax:2223, 2359`). Neither `lb_fn_install_trampoline` nor placed-address relocation
       runs at startup, so `(TBL as usize) == fn_addr(h)` evaluates to `0` natively (for both literal `T504` and
       non-literal `T504a` placements) while `1` in `--interp`.
     - For `const` items, scalar `const C: unsafe fn() -> i32 = h;` folds in `symbol_consts` to `CONST_INT` carrying
       `h`'s `SymbolId` (`compiler/mir/builder.ax:7660`), which `lower_operand` (`compiler/lir/builder.ax:2684`) lowers
       via `lb_fn_value` natively while `--interp` sees an integer `MirConst` of `TY_FN`, and aggregate `const` tables
       (`const VECS: [2]unsafe fn() -> i32 = [h, g];`) in `emit_const_tables` (`session.ax:1553`) currently scan only
       `find_str_locations` (omitting `fn` relocations and placed-address materialisation). Moreover, when a literal
       `@addr(C) fn` is referenced *only* from a `static`/`const` initialiser and never as an rvalue operand inside a
       function body, `lb_fn_value` never runs, so storing `C` into a table without startup trampoline installation /
       redirect registration would leave `C` unmapped at call time.

## Options

### D1 — Foreign callers of hosted placed functions without an executable trampoline at `A`
1. Force-write a 12-byte trampoline at `A` using `VirtualProtect(..., PAGE_EXECUTE_READWRITE)` even inside `.text`,
   `.rdata`, or `.data`. **Rejected:** overwrites adjacent compiled instructions or live static variables, corrupting
   the program and violating W^X.
2. Reject in-image or `static_addr`-relative `@addr(<expr>) fn` declarations in `--profile hosted`. **Rejected:** drops
   `REQ-OWNER-008` hosted relative function placement (`@addr(fn_addr(foo) + off) fn`, `@addr(static_addr(S) + off) fn`)
   certified by `T504a` and `T505`.
3. **Document as an architectural limit of `--profile hosted` (`AXS-UNS-026`, chosen):** in `--profile hosted`, a
   placed function whose address `[A, A + 11]` cannot host an executable trampoline is callable only from Axiom code
   (direct calls and redirected Axiom indirect calls); invoking such a pointer from foreign code is Undefined Behavior
   (`UB-11`). Foreign callbacks in `--profile hosted` must use an unplaced `extern "C" fn` (`AXS-UNS-034`) or a placed
   `extern "C" fn` whose `[A, A + 11]` lies in reservable/RWX memory outside any loaded module's 64 KiB allocation block
   after Axiom has evaluated the function value to install the trampoline. In `--profile freestanding` / `kernel` /
   `system` (`E13.6`, `T528`), `.at.text.<sym>` pins the function body itself at VMA `A`, so foreign and hardware vector
   callers work natively at `A` with no restriction.

### D2 — Placed `@addr`/`@at` function values in `static` and `const` initialisers
1. Make the divergence permanent (exempt `static` and `const` initialisers from `AXS-UNS-025` rule 1 in `--profile
   hosted`). **Rejected:** violates `INV-ORACLE-002` (oracle/native agreement) and breaks low-level dispatch/vector
   tables (`static VECTORS = [isr0, isr1]`, `ADR-0001 §1–2`, `SPEC-55 AXS-ADR-003`).
2. Leave `SPEC-50` claiming full parity on HEAD and file an immediate bug-fix task with an `xfail` test from `T504d`.
   **Rejected:** leaves `SPEC-50` untruthful on HEAD until that fix lands, exceeds `T504d`'s `paths:` (`[spec/decisions]`
   + lock `spec/SPEC-50-unsafe-ub-ffi.md`, which deliberately exclude `tests/`), and requires coordinated changes across
   `compiler/backend/session.ax`, `compiler/lir/builder.ax`, `compiler/mir/builder.ax`, `compiler/interp/interp.ax`, and
   `compiler/driver/pipeline.ax`.
3. **Document as a `--profile hosted` bootstrap limit in `SPEC-50` (`AXS-UNS-027`, `BOOTSTRAP-SHORTCUT(T504g)`) and
   schedule retiring task `T504g` in `P13` before `T313` (chosen):** `SPEC-50` states the hosted bootstrap limit
   truthfully on HEAD with its own rule ID (`AXS-UNS-027`), while `T504g` (`depends: [T504a, T504c, T504d, T504f]`,
   added to `T313`'s `depends:`) relocates hosted `static` and aggregate `const` placed-function slots through `A` at
   startup (moving immutable statics/const tables that contain placed functions from `.rdata` to `.data`, installing any
   reservable trampoline, and registering literal placed functions in the redirect helper), fixes scalar `const`
   `TY_FN` lowering in `--interp`, adds full `interp + native + native-O1` tests, and updates `AXS-UNS-027` in `SPEC-50`
   upon retirement.

## Decision

- **D1 (`SPEC-50 AXS-UNS-026`, cross-referenced from `AXS-UNS-023(c)`, `AXS-UNS-025` rule 2, and `UB-11`).**
  In `--profile hosted` native builds, an `@addr(E)` / `@at(E)` defined function `f` installs a 12-byte executable
  trampoline at `[A, A + 11]` (where `A = E`) if and only if `[A, A + 11]` is unmapped/reservable by `VirtualAlloc` with
  execute+write permission or is already committed with execute+write permission. Whenever `[A, A + 11]` cannot hold an
  executable trampoline (including addresses inside `.text`/`.rdata`, non-executable `.data`/`.bss`/stack/heap pages
  under W^X/DEP, or the uncommittable tail of a loaded module's 64 KiB allocation block), `[A, A + 11]` is left
  unmodified and `f` is reachable at `A` **only through calls emitted by Axiom** (direct calls to `f` and Axiom indirect
  calls redirected from `A` to `f`'s real entry). Passing `A` to a foreign caller (`extern "C"` library, OS callback, or
  foreign DLL) that invokes `A` without Axiom's indirect-call redirect is **unsupported in `--profile hosted`** and is
  Undefined Behavior (`UB-11`, `"invalid_fn_call"`). In `--profile freestanding`, `kernel`, and `system` (`E13.6`,
  `T528`, `SPEC-55 AXS-ADR-003, AXS-ADR-022..023`), `f` is emitted into a pinned `.at.text.<sym>` section at VMA `A`, so
  both Axiom and foreign/hardware callers invoke `A` directly.
- **D2 (`SPEC-50 AXS-UNS-027`, cross-referenced from `AXS-UNS-023(c)` and `AXS-UNS-025` rule 2; retired by `T504g`).**
  As an explicit `--profile hosted` bootstrap limit (`BOOTSTRAP-SHORTCUT(T504g)`), until `T504g` lands:
  - A `static` or `static mut` initialiser (scalar or aggregate) containing a defined `@addr(E)` / `@at(E)` function
    value `f` emits a static relocation to `f`'s real `.text` code address in hosted native builds rather than the
    placed address `A = E` (whereas `--interp` evaluates the slot to `A`), so `(SLOT as usize) == fn_addr(f)` is not yet
    guaranteed in `--profile hosted` native builds.
  - A `const` initialiser (scalar or aggregate) containing a defined `@addr(E)` / `@at(E)` function value `f` is subject
    to the same hosted bootstrap restriction (aggregate `const` tables in `.rdata` do not yet relocate or materialise
    placed function pointers at startup, and scalar `const` `TY_FN` items do not yet preserve `MIR_CONST_FN` identity in
    `--interp`).
  - Task **`T504g`** (`P13`, `depends: [T504a, T504c, T504d, T504f]`, required by phase gate `T313`) retires this
    bootstrap limit in `--profile hosted` by relocating `static` and aggregate `const` placed-function slots through `A`
    at module startup (moving affected immutable tables to `.data`, installing trampolines where `[A, A + 11]` is
    reservable/RWX, and registering placed functions in the module redirect helper) and aligning scalar `const` `TY_FN`
    evaluation in `--interp`; in `--profile freestanding` / `kernel` / `system`, `T528` resolves static relocations
    directly against the pinned `.at.text.<sym>` VMA `A`.

## Consequences

- `spec/SPEC-50-unsafe-ub-ffi.md`:
  - `Consolidates`, `## Tóm tắt`, section 3 heading (`AXS-UNS-020`..`027`), `UB-11` (`AXS-UNS-015`), `AXS-UNS-023(c)`,
    `AXS-UNS-025` rule 2, `AXS-UNS-053` (`REQ-OWNER-008` row), and `## Sources` updated;
  - New rules `AXS-UNS-026` (D1) and `AXS-UNS-027` (D2) appended to section 3 without renumbering any existing
    `AXS-UNS-*` rule ID;
  - No new diagnostic code (`AXS-UNS-050` unchanged; `UB-11` and `AX_FFI_NOT_IN_ORACLE` already cover invalid foreign
    calls) and no new `spec/invariants.md` entry required (`INV-UNS-004` and `INV-ORACLE-002` stand, with `T504g`
    restoring `INV-ORACLE-002` parity on `static`/`const` placed-function initialisers before `T313`).
- Board (`_workspaces/tasks/todo/`):
  - New retiring task `T504g` (`_workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md`,
    `owner: axiom-backend`, `model: opus`, `gate_model: sonnet`, `priority: 156`,
    `depends: [T504a, T504c, T504d, T504f]`, `covers: [REQ-OWNER-008]`, carrying ADR-0054 D3 companion sub-directory
    locks);
  - Phase gate `T313` (`_workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md`)
    gains `T504d, T504g` in `depends:`.
- Requirement catalogue (`spec/requirements/CATALOG.md`, `spec/requirements/OWNER.md`): unchanged (`REQ-OWNER-008` and
  `REQ-OWNER-003` remain intact).

## Sources

- `_workspaces/reports/T504a-qa.md` (round 0 §7, round 1 follow-up 2); `_workspaces/reports/T504a-report.md`
  (Notes for the architect #2); `_workspaces/reports/T505-qa.md` (F-2).
- `compiler/lir/builder.ax` (`lb_fn_value`, `lb_query_code_ok`, `lb_fn_install_trampoline`,
  `lb_redirect_placed_callee`); `compiler/backend/session.ax` (`emit_const_tables`, `find_agg_reloc_locations`,
  `backend_emit_one_static_item`); `compiler/mir/builder.ax` (`mb_build_expr_as_operand` const folding).
- `spec/SPEC-50-unsafe-ub-ffi.md` (`AXS-UNS-015` `UB-11`, `AXS-UNS-023(c)`, `AXS-UNS-025`, `AXS-UNS-034`,
  `AXS-UNS-035`); `spec/SPEC-55-fixed-address-declarations.md` (`AXS-ADR-003`, `AXS-ADR-022`, `AXS-ADR-023`);
  `spec/decisions/ADR-0001-fixed-address-declarations.md` (`§1–4, §7`);
  `spec/decisions/ADR-0034-oracle-independence.md` (`§1`);
  `spec/decisions/ADR-0053-addr-overlay-layout-recursion-and-shadow-aliasing.md`;
  `spec/decisions/ADR-0054-external-review-remediation.md` (`D3` monolith lock rule);
  `spec/requirements/OWNER.md` (`REQ-OWNER-003`, `REQ-OWNER-008`).
