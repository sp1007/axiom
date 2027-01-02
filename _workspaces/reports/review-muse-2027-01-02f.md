# Review of T798c, T799v, T558h and T461d (already on `main`)

These four commits were accepted on `main` by the local session without a review. This is the
review after the fact, at `944750f6`, on Windows. Verdict: all four may stay. No code was changed.

| Task | What was checked | Result |
|---|---|---|
| T799v (closure index in `mir_drop`) | Read the whole diff of `drop.ax`. Only one place changes `fn_sym` of a type after the index may exist (`mir/builder.ax`), and it tells the index. Object bytes of the compiler before (`32f1f33d`) and after, 174 programs, `-O0` and `-O2` | same bytes in 174 of 174 |
| T558h (bounds of a generic impl) | Own probes: nested generic impls and a `where` bound through three levels must compile; a missing bound on a method call, in a generic body, through `R.r(view(b))` and inside a closure must be refused | all as expected |
| T461d (fast math) | Own probe: 22 functions in `f64` and `f32` plus `powf`, `atan2`, `hypot`, 6000 inputs each, compared with the slow versions of `32f1f33d` | 300000 results, 0 bit differences; `-O0` equals `-O2` |
| T798c (ADR-0072) | Read the decisions | accepted: one pipeline, no pass in two copies, memory cap and proof per step |

The compiler rebuilds itself to a fixed point. CI of `main` was green at `944750f6`.

Not done here: the broad local test run (no code was changed by this review, CI was green), the
speed numbers of T461d, and the build time ratio of T799v.

The version of T799v on `muse` (`5eb4b1ed`) is older than the one on `main`; `main` is the right one.

## Tóm tắt

Bốn task do phiên chạy ở máy đưa thẳng vào `main` đã được duyệt lại và giữ nguyên: mã máy không đổi
ở 174 chương trình, 300.000 kết quả hàm toán giống từng bit, phép thử ràng buộc generic đúng, ADR-0072 hợp lý.
