# Speed of drawing code: Axiom against C (2027-01-01)

## Tóm tắt
Vẽ hiệu ứng kính mờ bằng Axiom chậm hơn C 6 đến 10 lần, và `sin` chậm hơn khoảng 130 lần. Lỗi nằm ở mã máy và thư viện toán, không ở thuật toán. Ba task: T798a (số thực bị chuyển
vòng qua thanh ghi nguyên), T798b (hàm nhỏ và struct nhỏ), T461d (`sin_f32` và các hàm `f32` khác). Dù nhanh như C, một luồng CPU vẫn không đủ cho 60 khung hình/giây
nếu vẽ lại toàn màn hình: thư viện phải chỉ vẽ phần đổi và dùng GPU (ADR-0071 D7).

## Numbers
1280 x 720, one thread, compiler of `main`, clang with `-ffp-contract=off`. One run each, other programs were active: read them as "about 10 times". The C sum is over the same kernels, but the pictures were not compared bit by bit.

| Stage | Axiom `-O1` | Axiom `-O2` | clang `-O0` | clang `-O2` | `-O2` / clang `-O2` |
|---|---|---|---|---|---|
| wallpaper, once (3 to 4 `sin_f32` a pixel) | 6195 ms | 5867 ms | 163 ms | 57 ms | 103 |
| blur of the whole picture, 3 passes | 454 ms | 494 ms | 316 ms | 79 ms | 6.2 |
| 6 glass panels | 260 ms | 156 ms | 106 ms | 15.5 ms | 10 |

`sin_f32`: about 1450 ns a call, `sinf` of the C library about 11 ns. 1 million calls at `-O2`: `cos_f32` 1.50 s, `tan_f32` 1.56 s, `exp_f32` 0.68 s, `ln_f32` 0.59 s.

The machine code of `glass_timed.ax` at `-O2`: 1510 scalar float instructions and 1071 times the group `movq r, xmm; mov e, e; movq xmm, r`, which does nothing useful.

## Run
```
axiomc build -O2 --std-root std _workspaces/reports/ui-speed/glass_timed.ax -o glass.exe && ./glass.exe
clang -O2 -ffp-contract=off _workspaces/reports/ui-speed/kernels.c -o kernels.exe && ./kernels.exe
```
