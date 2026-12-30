# T699a QA — vòng 0 (SPEC-92 boot/kernel capability)

HEAD `ee9a4d96`, nhánh `muse`. Chỉ đọc/kiểm, không sửa impl, không chạm file bẩn T599f/T655/T559d.

## Đạt

- Acceptance 1: `spec/SPEC-92-boot-kernel-capability.md` 526 dòng, có `## Tóm tắt`; kiểm bằng script:
  21 rule `AXS-BOOT-001..021`, mỗi rule đúng 1 sketch `+` và 1 sketch `-`, có dòng nguồn `[ADR-0057 ...]`;
  bảng §0 map đủ D3–D11 (+ Consequences → 021). Đối chiếu ADR-0057 D3–D11 từng mục: target/`@cfg`/manifest,
  `.efi` header fields + `extern "efiapi"`, asm modes/labels/`sym`/`const`/reloc, `bin`, code-model/no-SIMD/
  `@save_simd`/red-zone, QEMU `boot` + ESP + exit mapping + `REQUIRES-MISSING` → BLOCKED, probe UTF, biên
  core vs `examples/os/` — đều có rule tương ứng.
- `bin` layout (AXS-BOOT-011) khớp code hiện có `linker_emit_raw_binary_image` (`compiler/link/linker.ax:10274`):
  file bắt đầu ở VMA pin thấp nhất (section pin rỗng bị bỏ qua), section chưa pin xếp sau `A_max` căn 16 byte
  theo thứ tự linker, không lấp lỗ, gap `0x00`, `.bss` thuần chiếm span `0x00`, span > 256 MiB →
  `AX_LINK_IMAGE_TOO_LARGE`, pin tràn → `AX_LINK_AT_UNPLACEABLE`. Khác biệt `--image-base` so với T528/T528a
  được ghi rõ ở điểm 5. Ví dụ dương kiểm tay: pin `0x7C00`+`0x7DFE` → `.text` chưa pin ở offset `0x200`. Đúng.
- Probe UTF (AXS-BOOT-019): tính lại bằng python3 từ chuỗi NFC — UTF-8
  `58 69 6e 20 63 68 c3 a0 6f 20 74 68 e1 ba bf 20 67 69 e1 bb 9b 69` và dãy code point khớp spec;
  định dạng dump `AXU16` + 4 hex thường/đơn vị gồm CRLF+NUL, một `\n` — ghim chính xác.
- Acceptance 3 (phần lớn): diff SPEC-52 (`@save_simd` trong AXS-FRE-015 điểm 3, ghi chú `x86_64-uefi` trong
  AXS-FRE-010), SPEC-88 (AXS-XCMP-028 trỏ SPEC-92), SPEC-89 (2 hàng UEFI/bare-metal trỏ SPEC-92),
  `spec/INDEX.md` (+hàng SPEC-92, +tiền tố `AXS-BOOT-NNN`). SPEC-92: 0 lần `::`, 0 lần `:=`, 0 từ `var`.
- Acceptance 4: report có `## Files changed` đúng 6 file; `taskctl changes T699a` stage đúng 5 file spec/INDEX
  + report, không lọt file của task khác.
- `harness_check.py`: chỉ `PROBLEM core.hooksPath is '/dev/null'` (môi trường, có từ trước) + WARN guard hook
  tuỳ chọn; không lỗi spec.

## Lỗi phải sửa (FAIL)

### F1 — Mã chẩn đoán `AX_FFI_UNSUPPORTED_ABI` không tồn tại, trái SPEC-50/diagnostics
AXS-BOOT-005 (dòng 143, 152) và AXS-BOOT-021 (dòng 514) dùng `AX_FFI_UNSUPPORTED_ABI` và xếp nó vào nhóm
"Reused existing codes keep their SPEC-52/88/89 meanings". Mã này không có trong `compiler/diag/code.ax`,
`spec/diagnostics.md` hay spec nào khác. Mã chuẩn cho ABI không hỗ trợ trên target là `AX_FFI_UNKNOWN_ABI`:
SPEC-50 dòng 508/600, SPEC-53 ("Calling conventions rejected on the active target triple emit
`AX_FFI_UNKNOWN_ABI`"), `spec/diagnostics.md:597` ("unknown or target-unsupported ABI string").
SPEC-92 là spec chuẩn cho T699b–T699k nên mã sai sẽ lan sang impl/test. Sửa: dùng `AX_FFI_UNKNOWN_ABI`
ở cả 3 chỗ (hoặc, nếu cố ý thêm mã mới, chuyển nó vào bảng mã mới của AXS-BOOT-021 kèm message/span và
ghi rõ quan hệ với `AX_FFI_UNKNOWN_ABI` — nhưng phương án này nhân đôi mã cho cùng một điều kiện).
Cùng nhóm "reused": `AX_DRIVER_INVALID_PROFILE` hiện được định nghĩa là profile *không biết*
(SPEC-52 dòng 36/298, `spec/diagnostics.md:628`), còn AXS-BOOT-001 dùng cho profile đã biết nhưng không hợp
target (`hosted`/`system` trên `x86_64-uefi`). Mở rộng nghĩa là hợp lý nhưng phải ghi rõ là mở rộng
(ở AXS-BOOT-021 và/hoặc bảng SPEC-52), không khẳng định "keep their meanings".

### F2 — Tên file `--format pe` trên `x86_64-none` mâu thuẫn SPEC-89
AXS-BOOT-002: "`--format pe` (default, `<stem>.pe` image bytes; the file name follows the normal executable
naming of SPEC-89)". Nhưng hàng bare-metal của SPEC-89 (vừa sửa ở task này, dòng 70) vẫn ghi executable là
`<stem>.elf` (hoặc `<stem>.bin`). Vậy file PE mặc định tên `<stem>.pe`, `<stem>.elf` hay không đuôi —
spec không ghim, hai spec trỏ nhau cho hai đáp án. ADR-0057 D3 nói format mặc định `pe`, `elf` chỉ khi
T066 có. Sửa: ghim một tên trong AXS-BOOT-002 và sửa hàng SPEC-89 cho `x86_64-none` khớp (các `<arch>-none`
khác giữ `.elf` nếu muốn), để T699d/T699f và ví dụ `boot-esp: kernel.pe` (AXS-BOOT-018) nhất quán.

### F3 — Message template `AX_DRIVER_INVALID_CODE_MODEL` không khớp ca dùng ở AXS-BOOT-013
AXS-BOOT-013: `--code-model kernel` trên `x86_64-uefi` → `AX_DRIVER_INVALID_CODE_MODEL`. Nhưng template ở
AXS-BOOT-021 là "invalid code model <value>; expected small or kernel" — với `<value> = kernel` câu này tự
mâu thuẫn. Sửa: template/điều kiện phân biệt hai ca (giá trị lạ vs `kernel` trên target không nhận), kèm
span tương ứng; tiện thể nói rõ `--code-model small` tường minh trên `x86_64-uefi` có được nhận không
(hiện câu "accepted and ignored nowhere else" mơ hồ về đại từ).

## Chưa kiểm được

- Hành vi OVMF/QEMU thật (VT_UTF8 của OVMF 2025.11, commit edk2 `cf6a0a52b0`): không boot OVMF trong gate
  spec này; derivation ghi trong AXS-BOOT-019 và ADR-0057 Revisit để T699f kiểm lại — chấp nhận được cho
  task spec, nhưng chưa phải bằng chứng chạy thật.
- Encoding asm so với GNU `as`, header `.efi` qua `objdump -p`, grammar operand `sym(...)`/`const(...)`:
  chưa có code/test (đúng phạm vi T699b–T699k), chỉ kiểm tính đầy đủ/nhất quán của văn bản spec.
- `harness_check` đỏ vì `core.hooksPath=/dev/null` của môi trường VM, không thuộc change set này.

VERDICT: FAIL round=0

# T699a QA — vòng 1

HEAD `ee9a4d96`, nhánh `muse`, report `STATUS: COMPLETE round=1`. Chỉ kiểm, không sửa impl.

## F1/F2/F3 đã sửa

- F1: `AX_FFI_UNSUPPORTED_ABI` còn 0 lần trong SPEC-92; AXS-BOOT-005 và AXS-BOOT-021 dùng
  `AX_FFI_UNKNOWN_ABI` (SPEC-50, unknown/target-unsupported). `AX_DRIVER_INVALID_PROFILE` ghi rõ là
  mở rộng (known profile không hợp target) ở AXS-BOOT-001, AXS-BOOT-021 (exit 2, span, message nêu
  profile + target) và SPEC-52 AXS-FRE-002/050.
- F2: AXS-BOOT-002 ghim `<stem>.pe` mặc định trên `x86_64-none` (không `.elf`/không đuôi),
  `<stem>.bin` cho `--format bin`, `-o` ghi đè, kèm sketch `+`; hàng bare-metal SPEC-89 khớp,
  `<arch>-none` khác giữ `<stem>.elf`. Nhất quán ví dụ `boot-esp: kernel.pe`.
- F3: AXS-BOOT-021 tách case 1 (giá trị lạ) / case 2 (`kernel` trên target không nhận) kèm span;
  AXS-BOOT-013 khớp và ghim `--code-model small` tường minh được nhận trên cả `x86_64-none` lẫn
  `x86_64-uefi`, sketch `+`/`-` phủ cả hai ca.

## Gate

- Script: 21 rule `AXS-BOOT-001..021` duy nhất, mỗi rule 1 sketch `+` 1 sketch `-`, `## Tóm tắt`,
  D3–D11 đều có, 0 `::`/`:=`/từ `var`.
- `taskctl changes T699a` exit 0, stage đúng 5 file spec/INDEX + report + qa, không lọt file task khác.
- `harness_check.py`: chỉ `PROBLEM core.hooksPath is '/dev/null'` môi trường có từ trước + WARN
  guard hook tuỳ chọn; không lỗi spec.
- Task spec thuần: không code/test để chạy; hành vi OVMF/QEMU, encoding asm, header `.efi` chưa
  kiểm chạy thật (phạm vi T699b–T699k, đã ghi ở vòng 0).

VERDICT: PASS round=1
