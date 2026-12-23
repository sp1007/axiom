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
Bổ sung 2026-12-23: (5) thêm `.obj` hoặc thư viện vào lệnh link không làm mất khả năng ghim địa chỉ trong PE (sửa ngay trong T528a);
(6) không bao giờ tạo section PE vừa ghi được vừa thực thi được do nhiều địa chỉ ghim chung một trang (T528d);
(7) DLL không có địa chỉ cố định nên mục đặt chỗ (placement) trong DLL luôn bị báo lỗi, còn overlay thì dùng được; (8) overlay từ 4 GiB trở lên
dùng được trong `.obj`, `.lib`, `.dll`: symbol của nó không ai tham chiếu nên được bỏ khỏi file COFF; (9) mọi ảnh PE, kể cả không ghim địa chỉ,
phải theo giới hạn thật của Windows loader (T528e); (10) địa chỉ trong JSON là chuỗi hex (T528f).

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
  *Limits (amended 2026-12-23, measured on Windows 11 with hand-made images, T528a round 2):* the loader takes at most 0x77000000 bytes of SizeOfImage and 65535 sections
  (96 was the limit of Windows XP; our images require subsystem version 6.0). The first section must start exactly at SizeOfHeaders rounded up to a page, and each later one where
  the previous one ends. A hole after the headers is closed by a one-byte section `.axpad`, or by a larger SizeOfHeaders when a longer table or the pin leaves no room for it.
  A pin is rejected when the smallest possible section table covers it or when it ends past the size limit.
- **D3.** An address that does not fit the COFF container's 32 bits is never truncated: `--emit obj` reports
  `AX_LINK_AT_UNPLACEABLE`. Links from the in-memory `ObjModel` keep the 64-bit value.
- **D4.** Overlap checking uses the declared size of absolute symbols from the `ObjModel`. A COFF input carries no size, so
  an absolute symbol read from COFF counts as one byte.
- **D5 (2026-12-23, T528a-qa F3).** Extra `.obj` and library inputs do not change the placement rule. The default ImageBase is
  `0x1_4000_0000`, so every pin that PE can represent is above 4 GiB and a COFF copy of the Axiom module would refuse all of them.
  A freestanding or kernel PE link with fixed items therefore loads the Axiom module from the `ObjModel` and only the extra inputs
  from COFF, through the same link function as other multi-input links (`pe_link_multi_objs_and_libs_to_dest_hardened`). Options
  considered: a documented limitation (rejected: a boot program with one assembled object could not have a pin, and D2 promises exact
  placement when it is representable) and a separate task (rejected: about one parameter in files T528a already owns).
  D3 stays as it is for `--emit obj`. `--format bin` accepts extra `.obj` files, not libraries.
- **D6 (2026-12-23, T528a-qa notes; `T528d`).** Pins on one page share one PE section (D2). If the union of their permissions is writable and
  executable, the link fails with `AX_LINK_AT_UNPLACEABLE` instead of emitting such a section. Options: allow it (rejected: silently weakens
  W^X for the whole page) or drop a permission (rejected: faults at run time). `--format bin` has no permissions and is not affected.

- **D7 (2026-12-23, T528a-qa round 2).** A placed item in a DLL is always `AX_LINK_AT_UNPLACEABLE`: our DLLs are `DYNAMIC_BASE`, so no address in them is fixed, and D2 forbids a silent move.
  Rejected option: DLLs without `DYNAMIC_BASE` when they have pins (they fail to load as soon as the address range is taken, and lose ASLR). An overlay in a DLL is allowed at any address.
- **D8 (2026-12-23, T528a-qa F4, F5).** An overlay of 4 GiB or more is allowed in every artifact kind. Code uses its literal address, so nothing refers to its absolute symbol; when the
  object model is converted to COFF (`.obj`, `.lib`, the copy for a DLL link) and the address does not fit, the symbol is left out. If a relocation does name it, D3 applies. Placed items stay under D3.
  | Option | Verdict |
  |---|---|
  | Report `AX_LINK_AT_UNPLACEABLE` for such overlays in `.obj` / `.lib` | Rejected: HEAD builds them and they work; a kernel library that reads the local APIC in the higher half would have no way to be written (REQ-OWNER-014) |
  | Link DLLs from the `ObjModel` | Rejected here: solves F5 only, and changes a second link path |
  | Write a cut `Value` | Rejected by D3 |
  | **Leave out the symbol that nobody names** | Chosen: no information is lost that COFF could carry |

  Cost: a later link of that object cannot report an overlap between such an overlay and a pin of another object (D4 already sees COFF symbols as one byte). The driver converts models to
  COFF in one function, which reports a diagnostic whenever it fails.
- **D9 (2026-12-23, `T528e`).** The loader limits of D2 hold for every PE image, with or without pins. The first section RVA follows from the final section count, the size limit is 0x77000000
  (`AX_LINK_IMAGE_TOO_LARGE`), and the finished header is checked before anything is written. Before this, images without pins with 95 or more sections, or above 0x77000000, linked with rc=0 and did not load.
- **D10 (2026-12-23, `T528f`).** An address in diagnostic `data` (`address`, `image_base`) is a string such as `"0xffff8000fee00000"`. As a JSON number it would be negative (`i64`) or rounded by readers that use
  64-bit floats. Other integers are full signed 64-bit decimals.

## Consequences
- SPEC-55 AXS-ADR-022, AXS-ADR-023 and AXS-ADR-050 amended. New task T528a; T529, T313 depend on it; T699a reads it. D5 and D6: T528a, T528d; SPEC-55 AXS-ADR-002, 023, 050 and spec/diagnostics.md amended.
- D7 to D10: T528a (D7, D8), T528e (D9), T528f (D10); SPEC-55 AXS-ADR-022, 023, 050, SPEC-27 AXS-LNK-024 and spec/diagnostics.md amended.
- ELF `SHN_ABS` / pinned sections stay with the ELF writer epics (E16.x).

## Sources
SPEC-55 AXS-ADR-021..023, SPEC-04 AXS-EXT-070..072, ADR-0001 §3–4, ADR-0057 D7, `_workspaces/reports/T528-report.md`,
REQ-OWNER-003, REQ-OWNER-008, REQ-OWNER-011.
