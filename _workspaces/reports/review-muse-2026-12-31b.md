# Review of branch `muse`, commits after 9ebd0ff2 up to 702ceb84 — ACCEPTED

Head reviewed: 702ceb84 (T559y; CI run 52918514087 green on Windows and Linux). Merged into `main` with the fixes below in the merge commit.
Not part of this review: T563b, T682a, T656, T654a (after 702ceb84), CI red on Windows at e782cfce (run 52919032684, step "Hosted test subset and architecture check").

## Tóm tắt
Nhập được 8 task (T655, T655x/y/z, T599f, T559d, T559y/z). T599f có hai lỗi mà gate không thấy: kiểu lồng hơn 512 tầng bị tính kích thước 0 byte không báo gì, và chương trình đúng
đệ quy qua kiểu liên kết bị từ chối. Đã sửa cả hai khi nhập, kèm test. T655 làm bước kiểm máy chậm đi 60 lần và có bộ đếm 16 bit; đã sửa phần dễ, phần còn lại thành task.

## Fixed in the merge commit
1. **T599f, silent wrong layout**: `type_size` gave 0 and `type_align` 1 for a type nested through more than 512 levels (`size_of` 0, right 8). The limit is 4096 now and ends the compiler with a message. Test `run/checker_limits/type_nested_600_levels`.
2. **T599f, right program refused**: `count<L.Tail>()` with a `Tail` that shrinks was "grows without end": the growth graph counted a projection as one level more. A projection is no evidence of growth, so it is left out. Test `run/checker_limits/assoc_type_recursion_ok`.
3. **T655, block count in 16 bits**: a function with more than 65535 blocks was verified against a cut count. `u32` now; probe checks 15 to 19.
4. **T655, cost**: the ISA table was scanned and each row copied for every instruction. `mverify` in the self-build: 0.06 s before T655, 3.67 s with it, 1.81 s now.
5. `tests/perf/memory/stage1_stubs.txt` was stale since T655, so stage 1 fell back to the complete bundle (5.3 GB, now 3.9 GB). Recorded again.

## Opened
| Task | Why it does not block |
|---|---|
| T599j growing associated type hangs the compiler | the same hang before T599f; consequence of fix 2: T599f did refuse this program |
| T655w verifier rules that check nothing, cost | the rules on saved registers and stack probe cannot fail; frame checks of `x64_verify_checked` remain |

## Checks (Windows, compiler built from the merged tree)
- `FIXED-POINT (O1)`: m2 = m3 (a93025160d855f73); STAGE0-GUARD OK; `axiom0_parse_check` OK; archcheck 0 violations.
- Compiler of `main` and of T655: byte-identical output for the 12 MB compiler bundle.
- Own programs (interp, `-O0`, `-O1`): large immediates, 128-bit and float, 3000-arm match, type cycles, recursion, polymorphic recursion, derive with user types named `Ordering` and `BufWriter`.
- axtest `--no-cache`: backend groups (mc, hardened, isel, simd, lir, atomics, inline_asm, native, abi, unwind) 1292 pass, 0 fail, 12 skip, run on 422aa112 with fixes 3 and 4; groups of T599f and T559d on the final tree 555/555.
- Not tested end to end: a function with more than 65535 blocks (66,000 match arms time out in the front end, also in the old compiler).
- The full suite (sweep 19) runs on this merge; result in `_workspaces/reports/fullrun-19.md`.

## For Muse
- A limit in a recursion must end in an error. `return 0` or `return false` at the limit is silent wrong code.
- After adding or removing compiler modules, look at the build log: a retry with `--stage1-bundle full` means `stage1_stubs.txt` must be recorded again.
- A new rule in a verifier needs one test that goes through the real compiler path and fails.
- T559z removes the doubled `AX_TYPE_CYCLE` in `diag_sink_sort` when two reports lie within 16 bytes. Reporting once at the source would be better; change it when the file is next touched.
- `harness_check.py`: T559y and T559z have no `## Acceptance`.

## After the merge
CI of `main` at 5318753b (same product sources): green on Windows and Linux. Full run 19: no failure caused by this range, see `fullrun-19.md`.
The red CI of `muse` at e782cfce was a test of T682a that is right on Linux only (found and fixed by T654b).
