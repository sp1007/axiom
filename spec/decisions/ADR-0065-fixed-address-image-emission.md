# ADR-0065 — Fixed-address placements in final images: no silent relocation, `--format bin` first, driver wiring split out

Status: accepted (2026-12-22, architect, unblock of T528). Class: TYPE B (clarifies SPEC-55 AXS-ADR-022/023; no change
of language semantics). Revisit: yes (D2 may be relaxed once `--image-base` exists, T699g).

## Tóm tắt

T528 đã làm xong phần thư viện của object model và linker (symbol tuyệt đối, section ghim địa chỉ, kiểm tra chồng lấn,
ghi ảnh nhị phân thô) và phần chạy native ở profile hosted. Tuy nhiên chưa có mã nào trong driver/backend gọi phần thư
viện đó. Kiểm tra trực tiếp với compiler của T528: chương trình `--profile freestanding` có `@at(0x2000_0000) fn` vẫn đặt
hàm vào `.text` thường, giá trị khởi tạo của `static` ghim nằm ở `.data` thường trong khi mã đọc địa chỉ ghim, và
`--format bin` là tuỳ chọn không tồn tại.
Quyết định: (1) phần nối vào driver/backend thành task riêng T528a, bắt buộc trước T529 và gate P13, nên yêu cầu
REQ-OWNER-003/008 không bị bỏ; (2) ảnh PE không bao giờ được âm thầm đặt section ghim sang địa chỉ khác: đặt đúng địa chỉ
nếu PE biểu diễn được, nếu không thì báo lỗi `AX_LINK_AT_UNPLACEABLE` và gợi ý `--format bin`; (3) địa chỉ từ 4 GiB trở lên
không được cắt cụt khi ghi COFF, phải báo lỗi; (4) kiểm tra chồng lấn tính cả symbol tuyệt đối có kích thước.

## Context
- SPEC-55 AXS-ADR-022/023 require constant-address items to reach the object as absolute symbols / pinned sections, and
  the driver to support `--format bin`. T528's `paths:` contained only `compiler/{lir,target/x64,obj,link}`; the object is
  populated in `compiler/backend/session.ax` and the CLI lives in `compiler/driver`, so the end-to-end path was not
  reachable inside T528.
- Measured 2026-12-22 with `build-snap-T528/build/axiomc2.exe`: a freestanding `--emit obj` build of a placed `fn` and an
  initialised placed `static` has neither a pinned section nor an absolute symbol; the `static` initialiser is emitted in
  `.data` while the code loads from the literal address; `--format bin` gives "unknown option".
- A PE section RVA is a 32-bit, section-aligned offset from ImageBase, so not every address A is representable. The T528
  linker lays pinned sections out normally in a PE link, without a diagnostic.
- COFF `Value` and `VirtualAddress` are 32-bit; the T528 writer truncates larger values with `as u32`.

## Options
1. Widen T528 to the driver and backend. Rejected: mixes a finished, tested change set with a second sitting of work.
2. Accept T528 and record the gap as a limitation. Rejected: drops part of REQ-OWNER-003 and leaves a silent miscompile.
3. **Chosen:** T528 closes with the library layer and the hosted native path; T528a delivers the end-to-end path.
For PE images: (a) ignore the pin — rejected, silent wrong address; (b) always reject pins in PE — rejected, needlessly
strict for kernel images; (c) **chosen:** exact placement when representable, otherwise an error.

## Decision
- **D1.** T528a wires constant `@at`/`@addr` items to absolute symbols and pinned sections in unhosted profiles and adds
  `--format bin`. T529 and T313 depend on it. The hosted runtime-backing path (T504, T528) is unchanged.
- **D2.** In a PE image a section pinned at A is emitted at RVA `A - ImageBase` when `A >= ImageBase`, the end fits the
  32-bit image size, and the ordered section table can hold it (pins inside one page range share one PE section with zero
  gap fill). Otherwise the link fails with `AX_LINK_AT_UNPLACEABLE` (`data.symbol`, `data.address`, `data.image_base`) and
  help text naming `--format bin`. Overlays (absolute symbols) are never affected.
- **D3.** An address that does not fit the COFF container's 32 bits is never truncated: `--emit obj` reports
  `AX_LINK_AT_UNPLACEABLE`. Links from the in-memory `ObjModel` keep the 64-bit value.
- **D4.** Overlap checking uses the declared size of absolute symbols from the `ObjModel`. A COFF input carries no size, so
  an absolute symbol read from COFF counts as one byte.

## Consequences
- SPEC-55 AXS-ADR-022, AXS-ADR-023 and AXS-ADR-050 amended. New task T528a; T529, T313 depend on it; T699a reads it.
- ELF `SHN_ABS` / pinned sections stay with the ELF writer epics (E16.x).

## Sources
SPEC-55 AXS-ADR-021..023, SPEC-04 AXS-EXT-070..072, ADR-0001 §3–4, ADR-0057 D7, `_workspaces/reports/T528-report.md`,
REQ-OWNER-003, REQ-OWNER-008, REQ-OWNER-011.
