# Review of `muse`, 2027-01-01 (second part): T564y, T558x, T659, T678a, T663, T660

Nothing was imported: T558y blocks the whole chain from T558o on. Compiler for the probes: `b49c26d5` merged with `main`
(`39d0d5bd`), seeded build, fixed point `7ac61c644417aaf4`; T663 was probed from its source alone.

## CI of `main` was red at `39d0d5bd` (fixed here)
- `run/tls_clobber/qa_unwind_probe_overflow*.ax` died with 0xC00000FD / 0xC0000005 on the runner. The commit changed no code, the
  same compiler was green one commit earlier, and 160 of 160 runs pass on this machine.
- The runtime never called `SetThreadStackGuarantee`, so catching a stack overflow depended on the rest of the last guard page.
  Reproduced here: a vectored handler that takes 12 KB more stack gives 0xC0000005 every time; 8 KB still works. That the
  runner had less stack left because of a larger register context is an inference, not measured there.
- `d47bd3e2` was green without the fix, so the failure depends on the runner.
- Fix: 64 KiB are reserved on the main thread (`__ax_guarantee_main`, `compiler/link/import.ax`) and on each thread of
  `std.thread` (`win_thread_trampoline`). Up to 48 KB extra is caught now. Two new tests fail with the old compiler or the old
  `std`. Fibers keep the old behaviour: their default stack is 256 KB and was not examined.

## Commits
- **T564y** (`e78ee75d`): explicit pointer types. The commit also carries the whole compiler change of T558x; `7f7ae447` (T558x)
  holds only tests and reports. One task per commit, please.
- **T558x: refused again.** The reported programs are right, and so are 3 members, tuples, nesting and heap members. Two
  closures over one variable are not: `h.v` refilled by one closure and `h.other` by another loses a drop **without any
  panic**; other combinations stop in the interpreter or with a verifier error. Two members of a variable with a symbol number
  over 65535 are refused. Task T558y (priority 0), 13 programs in `_workspaces/reports/T558y/`.
- **T659**: `.so` and PIE load and call correctly (own `dlopen` program). `puts` output is lost when stdout is a pipe, and the
  oracle cannot see it because `print` writes the same word; undefined symbols and missing libraries are not reported; `-l`
  never looks for a file. Task T659a (priority 0).
  CI of `muse` is red on Windows since `122a3f22`: `ui/linux_target` still expects `--kind dll` to be refused. Reproduced here;
  reported to Muse.
- **T678a**: the five points are right; my probe of T678 gives the expected answers on `895bd51e` (registers 0 to 8 used before a
  variadic `i128`, remainder guard, 32-bit add, float compares, a 40 KB frame).
- **T663**: 54 of 603 instruction words differ from `aarch64-linux-gnu-as` (`fsub` -> `faddp`, `fmul` -> `fmulx`, `ldapr` -> `ldar`,
  `ccmn` -> `ccmp`, `fnmadd` invalid, 32-bit logical immediates refused). Task T663a (priority 0) with the comparison script.
  Relocations, veneers and system call numbers: no fault found by reading.

- **T660** (`895bd51e`, tests only; read, not run): `libc_interop.py` writes `libc-ok` with `puts` and never looks for it, so the lost
  output of T659 passes there too. Added to T659a.

## Third scan: T663z, T663a, T664a, T664
- **T663z**: right; no case of `ui/linux_target` was dropped. CI of `muse` green at `a43c89ff`.
- **T663a**: right, 603 forms agree with GNU `as` (`fcmp` with zero is a separate function now).
- **T664a**: 27 of 87 new vector words differ: `zip/uzp/trn` read the wrong register for an even first source, `.2d` forms are
  missing, and the PAC order is wrong in the plan. Task T664b (priority 0) with the script. Not wired into a build yet.
- **T664** (tests only; read, not run): says honestly what it cannot check (`NOT-CHECKED`); its first leg misses the vector encoders.

## Checks of the `main` fix
- Seeded build: fixed point `f1ab3f13066e7929`. `axiom0 build` of the bundle: rc 0.
- Broad pass: TOTAL 10936, PASS 10912, FAIL 0, SKIP 24 (now with `selfhost/link`, `selfhost/obj_link_driver`, `selfhost/driver`).
- `full_stage1_parity` and `reduced_compiler` PASS, `--no-cache`, run alone. archcheck 525 files, 0 violations; CI list checks OK.

## For Muse
1. Test with a second, independent tool: an assembler for an encoder, a C program for a library.
2. A test that looks for a text must be the only source of that text.
3. For a hidden flag, also test two owners of the flag, not only one owner with two places.

## Tóm tắt
Chưa nhập gì vào `main` vì T558x còn lỗi: hai closure ghi lại hai thành viên của cùng một biến thì mất một lượt drop, kể cả khi
không có panic (task T558y). T659 mất dữ liệu `puts` khi stdout là ống dẫn và không báo ký hiệu hay thư viện sai (T659a). T663 sai
54 trên 603 mã lệnh so với assembler thật (T663a). T678a đạt.
T663a đã sửa đúng; T664a lại sai thanh ghi nguồn ở `zip/uzp/trn` (T664b).
CI của `main` đỏ vì runtime Windows không dành trước stack để xử lý tràn stack. Đã sửa cho luồng chính và luồng phụ, kèm hai phép thử.
