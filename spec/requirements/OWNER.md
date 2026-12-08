# Owner requirements (highest priority)

Requirements stated directly by the project owner. They override every document in `docs/base`.
T110 must copy each row into `CATALOG.md` unchanged (same id) and keep this file as the source.
New owner requirements are appended here with the next id.

| REQ-OWNER-001 | grammar | v1-core | Binding and assignment use only `=` (`let x = …`, `let mut x = …`, `x = …`); `:=` and `var` are not Axiom syntax and get fix-it diagnostics | owner 2026-09-29; axiom-syntax Rule 1 | T001, T010, T011 |
| REQ-OWNER-002 | grammar | v1-core | `.` is the only namespace/library/path separator (`use std.io.print`, `Result.Ok(v)`, `Self.Item`); `::` is not Axiom syntax and gets a fix-it diagnostic; the resolver disambiguates dotted chains | owner 2026-09-29; axiom-syntax Rule 2 | T001, T010, T014 |
| REQ-OWNER-003 | layout | v1-full | In low-level code, variables, arrays, structs, functions (all static items with defined layout/ABI) can be declared at a fixed memory address (`@at(addr)`), as overlay or placement, and then used with ordinary syntax when the declaration is correct | owner 2026-09-29; ADR-0001 | EPIC(E13.6) |
| REQ-OWNER-004 | bootstrap | v1-core | The C Stage-0 compiler implements only the self-host subset; later features are written once, in Axiom, while core data models reserve extension points for them | owner 2026-09-29; ROADMAP R7 | T003a |
| REQ-OWNER-005 | layout | v1-full | Code in a DLL/EXE can bind functions and data of another module loaded in the same process at `module base + offset` (`@at(image("game.exe") + 0x1A2B30)`), resolved at load time, and call/use them with ordinary syntax; Axiom can produce PE DLLs (exports, DllMain initialiser, relocations) | owner 2026-09-29; ADR-0001 §5-6 | EPIC(E13.7) |
| REQ-OWNER-006 | linker | v1-full | On x86_64-windows Axiom emits and consumes every artifact kind: .obj and .exe (core), static .lib archives and .dll with import libraries (right after self-hosting, in axiomc); the core's data models reserve these kinds from day one | owner 2026-09-29 | T026, T028, T750, T751 |
| REQ-OWNER-007 | types | v1-full | In complex mathematical expressions mixing unsuffixed numeric literals (`1`, `-3`, `0x3F`, `0.5`, `6.0`) and variables of different numeric types (`i8..usize`, `f32`, `f64`) across nested arithmetic, bitwise/shift, unary, array-index, call, and comparison sub-expressions (e.g. `((a + i * k - 1) / (2 * n + u - 3)) * (w + 0.5) + (base - u * 4 + i) / (a * a / 6.0 - k + 2)` and `(((mask >> sh) & 0x3F) + delta * step - 5) * scale / ((1 << sh) + 3)`), the compiler automatically infers literal types and promotes narrower integer/float variables along a deterministic numeric lattice lowered to explicit MIR casts so no suffixes or manual `as` casts are required | owner 2026-10-21 | EPIC(E12.2) |
| REQ-OWNER-008 | layout | v1-full | In low-level/unsafe code, the memory address of any function (`fn`, `extern fn`, `@at` function) or variable/static (`static`, `static mut`, `@at` item, local, field/element place) can be obtained as a raw pointer or `usize` address (`address_of` / `address_of_mut` / `addr_of` and pointer/fn-pointer `as usize` casts) so programs can inspect, verify, pass, and bind addresses directly with `@at(...)` declarations | owner 2026-10-31; ADR-0001 §7 | EPIC(E13.6) |

| REQ-OWNER-010 | targets | v1-full | Executables and tests for non-host operating systems or CPUs are run under QEMU emulation (qemu-user / qemu-system, e.g. aarch64, riscv64, Android, other OSes), except x86_64-linux, which runs natively in the installed WSL Ubuntu x64; conformance tasks for those targets execute their test programs this way rather than only linking or inspecting them | owner 2026-12-03 | T652, T660, T664, T668, T672, T676, T680, T684, T688 |

| REQ-OWNER-009 | gpu | v1-full | On machines where RAM and VRAM are one physical pool (Apple Silicon, APU/iGPU, Grace/MI300A, Snapdragon/Mali), Axiom GPU programs use the shared memory without redundant copies, with the same program valid on discrete GPUs | owner 2026-11-10; ADR-0040 | T954, T955, T956, T957, T962, T963, T969, T989, T990, T991, T992 |

| REQ-OWNER-011 | targets | post-v1 | Axiom can be used to write UEFI and legacy BIOS bootloaders and OS kernels, as Rust, C and Zig can: the language and compiler provide the necessary low-level primitives (freestanding and UEFI `.efi` images, raw binaries, 16/32-bit boot-stub encoding in `unsafe asm`, a higher-half kernel code model, a no-SIMD kernel feature set, privileged instructions, interrupt handlers with optional SIMD-state saving, an OS-free `core` layer with `@global_allocator` and `@panic_handler` hooks); OS-specific support (UEFI bindings, kernel helpers, demo kernel) lives in optional libraries/examples outside core/std; the capability is proven by building and booting under QEMU (REQ-OWNER-010). Tier post-v1 = not a P23 prerequisite, scheduled in P16 at normal priority | owner 2026-12-08; ADR-0057 | T514, T528, T699a, T699b, T699c, T699d, T699e, T699f, T699g, T699h, T699i, T699j, T699k |

Note: rows referencing tasks will be completed with `covers:` entries by T111.

Status note 2026-10-01 (audit 2026-09-30, ADR-0002..0006): no owner requirement was dropped,
re-tiered or re-sequenced. The task ids in the rows above are unchanged; T003a additionally produces
`spec/selfhost-subset.tsv` for REQ-OWNER-004. The owner's rule that samples print
`Xin chào thế giới` (UTF-8, correct on pipe, file and console) is kept, and its console part is now
checked by a script instead of by eye (T042, T074; ADR-0005 §16, ADR-0006 §9).
