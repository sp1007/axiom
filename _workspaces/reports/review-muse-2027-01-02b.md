# Review of Muse, 2027-01-02 (second): `62e467bf`..`f10809b8`

Tasks: T599u, T408a. No defect found.

- T599u: `empty_pattern_sources.ax` (added as a test) takes an empty pattern over calls, tuples, `if`/`match`/block values, views, closures, arrays and loops: each of the 23 values is dropped once, the same in interp, `-O0`, `-O1`, `-O2`. Untyped integers: a later use fixes the type (`u8`, `u64`, `i16`), otherwise `i32`; a literal that does not fit and `1.5` are refused with a text that says what to write.
- T408a: every test with a seed or join stub carries its attribute. Without `@oracle_thread`, `race_ordinary_unsync.ax` no longer reports its race, so the attribute is what starts the simulated threads. Tests with real `std.thread` are unaffected.
- Windows, 5367 tests, `-j 5`: PASS 11120 FAIL 1 SKIP 24 (`encode/naked_body`, T599v). Fixed point, axiom0 build, `full_stage1_parity`, `reduced_compiler`: pass. CI of `muse` at `f10809b8`: green.

## Tóm tắt
Hai task T599u và T408a đạt, không phải sửa gì; nhập vào `main` tới `f10809b8` kèm một test mới.
