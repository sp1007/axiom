# Review of `muse` at `d8bcd71f` (T651q) — NOT imported

## Result
`--low-memory` for Linux refuses every multi-module program whose modules use the heap. These programs build on `main`. T659c
(priority 0) holds the defects and a reproduction; T659d (priority 1) holds two older defects found on the way.

| Check | Result |
|---|---|
| Seeded build on Windows | fixed point `22a599a9fa30c679` |
| `--low-memory` self-build on Windows | fixed point `1cb6b10a2a8f47b3`; 107-110 s, normal 78 s (1.4x); peak 334 MB, cap 512 MB |
| Normal build by the low-memory compiler | byte-identical to the normal compiler |
| archcheck | 534 files, 0 violations |
| `low_memory_matrix.py`, Windows target | as on `main` (only the older TLS defect) |
| `low_memory_matrix.py`, Linux target | 6 of 6 `--low-memory` builds fail; on `main` 0 |
| The same with a compiler running on Linux (WSL), -O1 | 3 of 3 `--low-memory` builds fail; the normal builds are right |

The broad test pass and the axiom0 build were stopped or not run, because the code is not imported.

The limit of 2x and the memory cap were not weakened: SPEC-76 keeps its numbers. The commit also contains code of T659b and removes
the task file of T659b from the board.

## Tóm tắt
Chưa nhập T651q. Tốc độ và bộ nhớ đạt (1,4 lần, 334 MB), nhưng trên Linux `--low-memory` không build được chương trình nhiều module
có dùng heap, trong khi `main` build được. Mở T659c (ưu tiên 0) kèm phép thử, và T659d cho hai lỗi cũ.

## Addendum 14:55 — red Windows CI of `d8bcd71f`
The failed test is `run/closure_refill/unwind_gen.ax [interp]`. It fails at random, also with the compiler of `main`, which the import
of T558o brought in and the review did not notice. The cause is older and wider: a closure that borrows a generator local lives across
`yield` and reads a dead stack frame; the simplest counter prints `11 78 78` natively. T563c (priority 0, `ci_fix`) holds it.

CI Windows đỏ không do T651q. Nguyên nhân là lỗi có sẵn trên `main`: closure mượn biến cục bộ của generator qua `yield` thì đọc vùng
stack đã chết. Mở T563c (ưu tiên 0).
