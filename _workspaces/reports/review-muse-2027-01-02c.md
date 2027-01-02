# Review of Muse, 2027-01-02 (third): T798a (`a1b90946`)

No defect found. Loads and stores of `f32`/`f64` stay in xmm registers; `+0.0` is `xorps`.

- Own probe (added as `tests/run/float_regs/float_bits_and_pressure.ax`): bit patterns after arithmetic, NaN payload, -0.0, slots written as one type and read as another, 20 live values, mixed arguments, all NaN comparisons. Same output as `main`, and in interp, `-O0`, `-O1`, `-O2`.
- `fuzz_native.py`, seeds 500001..500600, four levels: 0 differences.
- `glass_timed.ax` at `-O2`, minimum of 4 alternating runs, before -> after: glass6 126 -> 87 ms, blur 427 -> 343 ms, dock9 44 -> 30 ms, turned3 17.5 -> 12.3 ms, wallpaper1 4.25 -> 3.99 s. Check sum 757702231. The gain on this machine is smaller than in the report of T798a (measured on another machine against gcc).
- Left: calls in the pixel loops and structs through memory (T798b), the math library (T461d), float constants through `mov` + `movd`.
- Windows, 5370 tests, `-j 5`: PASS 11127 FAIL 1 SKIP 24 (`encode/naked_body`, T599v). Fixed point, axiom0 build, `full_stage1_parity`, `reduced_compiler`: pass. CI of `muse` at `a1b90946`: green.

## Tóm tắt
T798a đạt, nhập vào `main`. Kính nhanh hơn 31 %, blur 20 %; phần còn lại thuộc T798b và T461d.
