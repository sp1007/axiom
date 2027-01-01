# Review of Muse, 2027-01-02: `d8bcd71f`..`055ba815`

Tasks: T651q, T563c, T599g, T558z, T599r, T563d, T659c, T659b, T659d, T798d.

## Findings
| # | Task | Finding | Handling |
|---|------|---------|----------|
| 1 | T599r | `match` on a drop-free local was done in place; a guard that writes the variable made later arms read the new value (silent) | Fixed in `compiler/mir/lower/control.ax`: the scrutinee is always copied. Test `run/match_view/guard_writes_local.ax`, fuzzer `_workspaces/reports/T599r/guard_fuzz.py` |
| 2 | T599g | The block after a `never` call emits nothing on x64; if the callee returns, the processor runs into the next function | T599v; `encode/naked_body/naked_body.test` admitted to the baseline until then |
| 3 | T599g | Expected texts of `selfhost/own_mir_verify` lacked the new help lines | Goldens updated; the 20 differences are added `= help:` lines only |
| 4 | T651q, T659c | `run/linux_x64/multi` and `e16_9 elf_structure` required the `--low-memory` image to equal the default image, against AXS-MEM-010 | SPEC-80 AXS-ELFS-056 and both tests changed: same behaviour, and the same bytes when built twice |
| 5 | T798d | Seven tests of `tools/reachcheck` failed on Windows (CRLF) | Test driver fixed |
| 6 | harness | Accept was impossible for hours: no GitHub API requests left for the address of Muse | `ci_status.py` reads the public status badge (`b622b112`) |
| 7 | older | The interpreter takes functions for threads by name; `print_int` of an untyped integer variable | T408a, T599u |

## Own probes
- Low memory: `low_memory_matrix.py` 0 wrong on Windows and Linux. Two modules with functions named like the std heap helpers (`round_up`, `class_of`, `zero_range`) keep their own; the same strong `@no_mangle` name in two modules is a duplicate-symbol error in all four build forms, also for heap-helper and `__ax_` names.
- Paths (T659d): six spellings of a project path, with and without `--low-memory`, and `main.ax` from inside `src`.
- `reachcheck.py` fails for a planted unused module.

## Runs
- Windows, `-j 5`, 5363 tests: TOTAL 11135 PASS 11110 FAIL 1 SKIP 24. The failure is `encode/naked_body` (T599v).
- Fixed point of `axiomc`; axiom0 builds the bundle; `full_stage1_parity` PASS. `reduced_compiler` failed (stale stub list: `mir_place_local` is reached now) and passes after `bootstrap.py --record-stage1-stubs`.
- `archcheck`, `reachcheck`, `taskctl validate`, `reqcov --strict`: OK.
- CI of `muse` at `055ba815`: Linux green; Windows red only in the seven tests of finding 5.

## Verdict
Imported into `main` up to `055ba815` with the fixes above.

## Tóm tắt
Duyệt 10 task của Muse, nhập vào `main` tới `055ba815`. Claude sửa: `match` đọc nhầm giá trị khi điều kiện nhánh ghi vào biến đang xét; quy tắc và hai test về `--low-memory`; kết quả mong đợi của test tự biên dịch; danh sách hàm rỗng; test `reachcheck` trên Windows. Còn lại T599v (thiếu lệnh chặn sau lời gọi không trả về), T408a, T599u.
