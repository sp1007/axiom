# Review of Muse, 2027-01-02 (fourth): T798b, T599b (`9d11eb69`)

| Task | Finding | Handling |
|------|---------|----------|
| T798b | Renumbering blocks in `cfg_simp` changed the `-O1` MIR text; `selfhost/interp_opt/qa_interp_opt_native.ax` failed (`selfhost/opt` was saved by a threshold) | `opt_cfg_renumber_rpo` runs only on the inliner's copy of the callee (`pipe_o2_try_inline_call`); the threshold is gone |
| T798b | Only the inlining half of the scope is done; structs of floats still go through memory | T798h (waits for T798c) |
| T599b | Two older `ui` tests expected the former codes; CI of `muse` red | Expectations changed to `AX_TYPE_CANNOT_INDEX` |
| T599b | `n(id("q"))` and `fn lit() -> view<[u8]> { "xin" }` are refused (safe, was refused before too) | T599w |
| older | `impl Copy for S {}` is accepted and has no effect | T599x |

## Own probes
- `tests/run/small_structs/inline_branchy_callees.ax`: changed by-value parameters, aliases, early results, loops in callees; `tests/run/str_bytes/str_bytes_positions.ax`: 21 values checked against a Python computation. Same output in interp, `-O0`, `-O1`, `-O2`.
- `fuzz_native.py`: seeds 600001..600500 and 700001..700500, 0 differences.
- Speed, `glass_timed.ax` `-O2`, minimum of 4 alternating runs, T798a -> now: blur 334 -> 321 ms, glass6 84 -> 84 ms, wallpaper1 3.88 -> 3.59 s. `vs_c`: `enum_match` 46.9 -> 29.3 ns; the pairs that looked slower in a short run are equal in a long one.

## Runs
- Windows, 5383 tests, `-j 5`: PASS 11151 FAIL 3 SKIP 24: `encode/naked_body` (T599v) and the two tests of the third row, which pass after the change. Fixed point, axiom0 build, `full_stage1_parity`, `reduced_compiler`: pass.
- CI of `muse` at `9d11eb69`: red on both systems only in those two tests.

## Tóm tắt
Nhập T798b và T599b. Claude sửa: thứ tự khối lệnh ở `-O1` giữ nguyên, hai test đợi mã lỗi cũ. Mở T798h, T599w, T599x. Blur và kính vẫn chậm hơn C khoảng 9 lần.
