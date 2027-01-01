# Review of `muse` at `fe99a837` (T563c), `051362ba` (T599g), `dd9bf895` (T558z) — not imported yet

| Task | Result |
|---|---|
| T563c | right. 10 further ways to keep a borrowing closure across `yield` are refused; correct generators still run. T563d (priority 1): empty error text, `yield` as the last line of a loop |
| T558z | right. `outer_panics.ax` prints `d1 d20`, exit 101; `refill_fuzz.py` 960 programs, 0 wrong |
| T599g | **defect**: a closure that destructures a captured variable frees it twice. T599r (priority 0) |

Nothing is imported: T563c and T558z lie on T651q (waits for T659c), and T599g waits for T599r.

Checks: seeded build fixed point `98e26b7b1c386c49`; 738 random programs compare `let P { a, .. } = h` with `let a = h.a` in interp, -O0
and -O1 with panics, no silent difference; 30 cases of deferred `let` and `never` right. The broad pass and the axiom0 build were not
run on this state. They run before the import.

Older defect found on `main`: `let P { .. } = view(w)` drops garbage (T599r, point 2).

## Tóm tắt
T563c và T558z đạt. T599g có lỗi giải phóng bộ nhớ hai lần khi destructuring biến bị closure bắt: mở T599r (ưu tiên 0). Chưa nhập gì
vào `main`, chờ T659c và T599r.
