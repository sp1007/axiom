# Review of branch `muse`, commits after 702ceb84 up to 32cd1cae — ACCEPTED

Head reviewed: 32cd1cae (T799y; CI run 52961289281 green on Windows and Linux). Merged into `main` with the fixes below in the merge commit.
Not part of this review: T599i (4a0e9350, changes `compiler/mir/drop.ax`) and T662 (fbc5d60b), pushed while the review ran.

## Tóm tắt
Nhập 9 task: T563b, T682a, T656, T654a, T654b, T599j, T799z, T655w, T799y. Hai lỗi thật phải sửa khi nhập: T599j từ chối chương trình đúng (kiểu liên kết kiểu `Zip<A.Tail, B.Tail>`), và
T655w vẫn không kiểm tra gì với khung stack lớn vì bộ giải mã prologue gặp lệnh lạ thì âm thầm quay về giả định cũ. Hai test hỏng mà CI không chạy cũng đã sửa và đưa vào CI.
Bộ nhớ dựng stage 1 đo trên Windows còn 3.403 MB (giới hạn 3.634 MB).

## Fixed in the merge commit
1. **T599j, right programs refused**: growth was estimated from how deep a parameter sits in the associated type, over every impl of the trait. `Zip<A.Tail, B.Tail>`, `Wrap<A.Tail>`, an impl that grows once and then shrinks, and a call through another generic function were all "grows without end" (`main` ran them). It is reported now only when it is certain: a concrete call selects the impl, the next argument selects the same impl, and one argument position wraps its own previous value. Tests `run/checker_limits/assoc_{zip,wrap,indirect,once}_ok`.
2. **T655w, the stack probe rule still checked nothing**: the prologue decoder did not know `sub/cmp rax, imm32` with a REX prefix, which every probe loop has, and an unreadable prologue fell back to "assume it is right". So each frame of 4096 bytes and more was never checked. The form is decoded now, and a prologue that cannot be read is an error (`VERIFY_ERR_PROLOGUE`) instead of a silent pass.
3. **T599j, Windows part of `out_of_memory`** failed: a C file number was used as a Windows handle, so the output was lost, and the sizes were those of Linux address space. Sizes 24/32/40 MB on Windows.
4. **T656 `e16_1_conformance`** did not compile: it still had a 16-bit block count (`u32` since the previous review).
5. Tests 3 and 4 are in both lists of the hosted CI now; CI ran neither, so it was green with both broken.

## Opened
| Task | Why it does not block |
|---|---|
| T599k growth through another generic function hangs the compiler | the same hang on `main` before; the depth limit is not reached, cause unknown |

## Accepted with a remark
- T655w asks for `mverify` <= 0.5 s: 0.87 s measured here (1.81 s before). Good enough; no task.
- T799z stubs 4119 functions (2805 before) in the reduced stage-1 bundle. A stub that is reached ends stage 1 with exit 97 and the build falls back to the complete bundle, so it cannot give a wrong compiler, only a slow build.
- Under a memory limit of 16 MB or less the Windows compiler still ends with an access violation, not a message (24 MB and more: message).

## Checks (Windows, compiler built from the merged tree)
- Full chain axiom0 -> c1 -> c2 -> c3 on the merge without fixes: FIXED-POINT, reduced stage-1 bundle, no fallback. Final tree (seeded): FIXED-POINT (O1) ef0a4f0be89f0d6d, STAGE0-GUARD OK, `axiom0_parse_check` OK, archcheck 0 violations.
- memgate `b5_axiom0_stage1`: 3403 MB, PASS (3931 MB in sweep 19, limit 3634).
- axtest `--no-cache`, `conformance/`: 1714 pass, 0 fail, 1 skip (compiler before one dead assignment was removed from `session.ax`).
- axtest on the final compiler, nothing cached: `run encode ffi link lir std build ui` and the self-host groups of the backend, types and abi: 8374 pass, 0 fail, 7 skip.
- `std_index_release` 6 of 6 (T799y).
- Own programs at -O0 and -O1: associated types that shrink, grow once or grow for ever; 12 frame sizes around 4096 bytes; a generic `gen fn` inside another with drops and an early break; `@cfg` on match arms, variants, tuple fields and initializers.
- A compiler that refuses unreadable prologues was used to find fix 2; the final compiler does the same and builds itself.
- Not run: the rest of `tests/selfhost` and `tests/perf` (next full run).

## For Muse
- When a check cannot decide, it must not pass silently. In a verifier that is an error; in a rule that refuses programs it is no report.
- Before accepting a rule that refuses programs, write right programs that look similar and run them on `main` too.
- After merging `main`, run the tests of your own unreviewed tasks again: `e16_1_conformance` was broken by the merge and CI did not run it.
