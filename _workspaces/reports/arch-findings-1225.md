# Open findings become tasks (architect, 2026-12-25)

## Tóm tắt

Danh sách lỗi còn mở trong `HANDOFF.md` nay thành 14 task. Các lỗi nhóm 1 đã được chạy lại bằng một compiler gần HEAD hoặc đọc thấy trong mã nguồn (cột "Checked" ghi rõ).

**Nhóm 1: chương trình được chấp nhận nhưng chạy sai hoặc hỏng bộ nhớ. Làm trước.**
- Ký tự `'\u{0}'` cho ra 117, và `'\x00'` cho ra 120 (T599d). Sửa nhỏ, chạy ngay được.
- Biến cục bộ bị một thread khác đọc sau khi đã huỷ, khi closure đi qua một hàm generic (T558m).
- Lệnh assembler mà compiler không biết thì bị bỏ qua, không báo gì (T534a).
- Nhiều phép kiểm tra an toàn chỉ xem 16, 64 hay 256 mục đầu rồi coi như đạt (T558n). Ví dụ: giá trị không được phép gửi sang thread khác vẫn được nhận nếu nằm sâu 40 lớp struct.
- Trên Windows, hàm của người dùng tên `axiom_panic` hay `__ax_host_print` thay mất hàm của hệ thống: chương trình sập hoặc mất chữ in ra (T651n).
- Trên Windows, biến môi trường `AX_FT` bị dùng như một địa chỉ bộ nhớ (T651p).
- Khoảng 100 chỗ trong compiler dựa vào việc một trường nằm đầu struct; thêm trường mới có thể làm compiler sập (T799o).

**Nhóm 2: compiler từ chối chương trình đúng, hoặc sập khi biên dịch.** Không tạo ra chương trình sai, nên xếp sau việc đưa compiler lên Linux: T651o, T599e, T599f, T599g, T558o, T558p, T599h.

**Quyết định về ngôn ngữ (ADR-0069).** Khi gọi `x.m()`, compiler tìm hàm của chính kiểu đó trước, rồi trait mà module có nhắc tới, rồi mọi trait còn lại. Người dùng không phải nhớ `use` trait. Không chương trình nào đang chạy đúng bị đổi nghĩa.

Task T558e được đưa lên sớm (178 thành 13) vì T599e cần nó. Không yêu cầu nào bị bỏ.

## Run order

T599d, T558m, T534a, T558n, T651n, T651p, T799o, then (after T651g, T651h, T651i) T558e, T651o, T599e, T599f, T599g, T558o, T558p, T599h.

Can start now: T599d and T651p. T558m waits for T558i; T534a and T651n wait for T651f and T799l; T799o waits for all three; T558n waits for T558m.
Many of them edit `compiler/own`, `compiler/types/check`, `compiler/mir/builder.ax` or `compiler/driver/pipeline.ax`, so they run one after the other.

## Findings and tasks

Compiler used: `build-snap-T651f/build/axiomc2.exe` (read only; built before T559a). Programs: `_workspaces/parked/arch-findings-1225/`.

| Finding | Checked | Task |
|---|---|---|
| `'\u{0}'` = 117; new: `'\x00'` = 120 | run, interp + native; cause read | T599d |
| closure with view captures reaches a thread; scoped thread outlives a local | run (g2_*, g6_*) | T558m |
| unsupported asm lines vanish; `@naked` writes through an argument | run (asm1, naked_param); cause read | T534a |
| silent limits: `Send` at depth > 16, 257 generator variables, 130 yields, partial move at depth 20 | run; the other places read only | T558n |
| 16 successors of a switch (`own_term_successors`, `cap_term_successors`) | read; **not reachable** in tests with up to 24 arms and 20 awaits | T558n |
| more than 64 captures | closed by T558i according to its QA | recheck in T558n |
| program function `axiom_panic`, `ax_main`; new: `__ax_host_print`, `__ax_host_print_int` | run | T651n |
| vector lane out of bounds not caught by `catch_unwind` | run (simd) | T651n |
| `AX_FT` / `AX_DT` read as addresses | run: exit codes 2 and 32; source read | T651p |
| first-field casts | read: 107 lines of the suspicious form, about 100 real | T799o |
| `let r = a[0]` drops twice | reproduced earlier (T558l) | T558l; its scope now follows AXS-OWN-008: refuse |
| std function used only outside the first module, in `[f; n]`, in a static table | run | T651o |
| private generics with the same name and different signatures | run: `AX_LINK_ABI_MISMATCH` | T651o |
| `--kind lib` without generic instances | not repeated | T651o |
| ambiguous `clone` through an indirect import | read (the binary used is older than T559a) | T599e, ADR-0069 |
| `impl Go for W<i32>` next to `W<R>` | run | T599e |
| stack overflow on `impl [S { a: 4 }.n()]u8`; endless instantiation | run | T599f |
| out of memory without a message | not repeated | T599f |
| `w = step(w)` with `--panic unwind` | run | T558o |
| `let x: T` in both arms, `panic` at the end, `let H { k, .. }` | run | T599g |
| `print_int(if c { 1 } else { 0 })` | not repeated (T799j) | T599g |
| closure ending in `return`, `u1.ax`, `trait_gen.ax`, `Fn` parameter, `AX_VERIFY_CALL_SIGNATURE` in `check` | run, except the `Fn` parameter | T558p |
| or-pattern that binds a name; fields separated by line breaks | run | T599h |
| no SPEC-10 rule for closures callable once | | SPEC-10 AXS-OWN-009 written |
| closure in a default method (`x5.ax`) | run | exists: T558j |
| `let z = *r` on a captured view | | exists: T588 |
| `Self.Item` through a supertrait | run | exists: T599c |
| derived impl of `W<[3]i32>` | | exists: T559c |

## Left in HANDOFF.md, without a task

- Test and harness weaknesses (time limits, SKIP or PASS verdicts, hand-written provider list, snapshot logs): they belong to the orchestrator or the next QA task.
- Small Windows and Linux std differences, `.a` / `.so.` in directory names, unwritable output (T528f), overlays: rare, with a way around.
- Slow generated code: T799l runs; the owner wants the rest after the core tasks.
- Size limit of the build cache: needs its own rule in SPEC-110; do it before a cache per module (T799 drafts).
- Questions still open for the architect: `static mut` read in comptime, `v[i]` for `Vec`, D7 of ADR-0065 for functions, the amendments of SPEC-80 from T651-qa.

## Files changed

- _workspaces/HANDOFF.md
- _workspaces/reports/arch-findings-1225.md
- _workspaces/parked/arch-findings-1225/ambig.ax
- _workspaces/parked/arch-findings-1225/arrlen.ax
- _workspaces/parked/arch-findings-1225/asm1.ax
- _workspaces/parked/arch-findings-1225/char0.ax
- _workspaces/parked/arch-findings-1225/closret.ax
- _workspaces/parked/arch-findings-1225/deep20.ax
- _workspaces/parked/arch-findings-1225/deep3.ax
- _workspaces/parked/arch-findings-1225/fntable.ax
- _workspaces/parked/arch-findings-1225/fntable2.ax
- _workspaces/parked/arch-findings-1225/g2_gen_let.ax
- _workspaces/parked/arch-findings-1225/g2_gen_mut.ax
- _workspaces/parked/arch-findings-1225/g2_gend_read.ax
- _workspaces/parked/arch-findings-1225/g6_let_inner.ax
- _workspaces/parked/arch-findings-1225/g6_mut_inner.ax
- _workspaces/parked/arch-findings-1225/gen257.ax
- _workspaces/parked/arch-findings-1225/genyield130.ax
- _workspaces/parked/arch-findings-1225/genyield5.ax
- _workspaces/parked/arch-findings-1225/growing.ax
- _workspaces/parked/arch-findings-1225/let_arms.ax
- _workspaces/parked/arch-findings-1225/mainname.ax
- _workspaces/parked/arch-findings-1225/naked_param.ax
- _workspaces/parked/arch-findings-1225/name_host_print.ax
- _workspaces/parked/arch-findings-1225/orpat.ax
- _workspaces/parked/arch-findings-1225/panicname.ax
- _workspaces/parked/arch-findings-1225/panictail.ax
- _workspaces/parked/arch-findings-1225/panictail2.ax
- _workspaces/parked/arch-findings-1225/patuse.ax
- _workspaces/parked/arch-findings-1225/send2.ax
- _workspaces/parked/arch-findings-1225/send40.ax
- _workspaces/parked/arch-findings-1225/simd.ax
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T316-phase-p16-gate-targets-platforms.md
- _workspaces/tasks/todo/T534a-e13-1-unsupported-asm-is-an-error.md
- _workspaces/tasks/todo/T558e-e14-2-derived-operations-call-trait-method.md
- _workspaces/tasks/todo/T558l-e14-2-move-out-of-array-element-drops.md
- _workspaces/tasks/todo/T558m-e14-2-closure-views-escape-into-threads.md
- _workspaces/tasks/todo/T558n-e14-2-no-silent-fixed-limits.md
- _workspaces/tasks/todo/T558o-e14-2-captured-variable-refill-under-unwind.md
- _workspaces/tasks/todo/T558p-e14-2-correct-closures-refused.md
- _workspaces/tasks/todo/T593-e14-6-array-repeat-and-element-moves.md
- _workspaces/tasks/todo/T599c-e14-6-associated-type-in-free-function-signatures.md
- _workspaces/tasks/todo/T599d-e14-6-zero-char-literal-escapes.md
- _workspaces/tasks/todo/T599e-e14-6-method-lookup-tiers.md
- _workspaces/tasks/todo/T599f-e14-6-compiler-ends-with-a-message.md
- _workspaces/tasks/todo/T599g-e14-6-obvious-control-flow-is-accepted.md
- _workspaces/tasks/todo/T599h-e14-6-or-patterns-with-bindings-and-line-separated-fields.md
- _workspaces/tasks/todo/T651n-e16-9-program-names-equal-to-runtime-names.md
- _workspaces/tasks/todo/T651o-e16-9-every-used-std-function-is-emitted.md
- _workspaces/tasks/todo/T651p-e16-9-windows-handle-tables-not-in-environment.md
- _workspaces/tasks/todo/T699c-e16-14-asm-privileged-instructions-local-labels.md
- _workspaces/tasks/todo/T799f-e18-8-smaller-repeated-lookups.md
- _workspaces/tasks/todo/T799o-e18-8-no-first-field-pointer-casts.md
- spec/ROADMAP.md
- spec/SPEC-03-core-semantics.md
- spec/SPEC-10-ownership.md
- spec/SPEC-61-reflection-derive.md
- spec/decisions/ADR-0069-method-lookup-visible-traits.md
