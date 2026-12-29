# T532 report — load-time module resolver, indirect slot codegen & PE DLL/EXE initialiser failure hooks

## Summary

Implemented the native lowering and linker synthesis and the acceptance
oracle. Round 0 was BLOCKED on the MIR operand visitor in
`compiler/driver/stages/objemit.ax` not knowing rvalue kind
`MIR_RVALUE_IMAGE_BASE` (16, T531); the architect extended paths
(objemit.ax, compiler/opt, compiler/mir) and round 1 fixed it: the visitor
now treats IMAGE_BASE as a leaf (its use_op is a module-name string constant
or integer 0, never a symbol reference). Native Windows bodies containing
image()/image_self() build at -O0 and -O1; no sibling exhaustive switch in
opt/mir needed changes (operand collectors skipping the const use_op is
correct, proven by the -O1 build and oracle).

## What was implemented (in paths)

- `compiler/lir/builder.ax`: `lower_rvalue` now handles
  `MIR_RVALUE_IMAGE_BASE` via new `lb_lower_image_base`.
  - `image_self()` lowers to `LIR_INST_FN_ADDR` of `__ImageBase`
    (RIP-relative LEA to RVA 0, so ASLR/rebase yields the real load base).
  - `image("name")` lowers to a no-arg call of the linker-synthesised stub
    `__ax_modbase$<lowercase hex of the UTF-8 name>` returning `usize`
    (pattern copied from `lb_call_addr_fn`, including the BB split). The
    `__ax_` prefix keeps it out of `dll$func` import interpretation, and hex
    keeps arbitrary module names symbol-safe. All new pointer bindings carry
    explicit type annotations (axiom0 lesson from CI #318).
- `compiler/link/import.ax`: new `linker_emit_modrel_runtime(ctx,
  axiom_start_offset, is_dll)`, modelled on `linker_emit_panic_hook_slot`. It
  scans relocations (snapshot count, `dsec == 0`) for distinct undefined
  `__ax_modbase$<hex>` symbols and any `__ImageBase` reference, then:
  - defines `__ImageBase` as defined, `sec = null`, `offset = 0`, not
    absolute (RVA 0);
  - per module emits an 8-byte zero `.data` slot `__ax_modslot$<hex>`, the
    UTF-16LE module name `__ax_modname$<hex>` in `.rdata` (hex-decode +
    UTF-8→UTF-16 including surrogate pairs), and a stub
    `mov rax, [rip+slot]; ret` defining `__ax_modbase$<hex>`;
  - emits a descriptor table `__ax_modrel_table..__ax_modrel_table_end` in
    `.rdata`: 24-byte entries `{slot_ptr, name_ptr, offset = 0}` with
    `IMAGE_REL_AMD64_ADDR64` relocations (so DLL rebase gets DIR64 entries)
    plus a zero sentinel. The overlay offset stays in the addr-fn arithmetic,
    so slots hold the plain module base;
  - emits machine-code resolver `__ax_resolve_module_bindings() -> bool`:
    walks the table, calls `GetModuleHandleW` through
    `__IAT_GetModuleHandleW` (auto-imported from KERNEL32 by
    `import_discover_from_relocs`), stores `base + entry.offset` into each
    slot, returns false on the first missing module. Skipped if the input
    already defines the resolver (T751 hook);
  - EXE: emits wrapper `__ax_modbase_start` (call resolver; on failure return
    101 so `axiom_start` exits 101 before user code; on success call the
    previous `axiom_start_offset + 59` target, `main` or `__ax_main_guard`)
    and retargets that relocation. `AXIOM_START_CODE` is untouched. Images
    with no module bindings are byte-identical to before.
  - DLL: returns after emitting the resolver; the existing
    `_DllMainCRTStartup` already calls `__ax_resolve_module_bindings` on
    `DLL_PROCESS_ATTACH` and returns FALSE on false, so `LoadLibraryW`
    returns NULL for a missing module.
- `compiler/link/linker.ax`: calls `linker_emit_modrel_runtime` from all four
  finalize flows (EXE v1/v2 after `linker_emit_unwind_runtime`, before
  dollar-rewrite/import discovery; DLL v1/v2 before
  `linker_emit_dll_runtime_stubs` so its defined-check sees the resolver).
  The three `sym_rva = (*target_sec).rva + target_off` loops now treat
  `target_sec == null` as `sym_rva = target_off` (for `__ImageBase`).
- `compiler/link/mod.ax`: re-exports `linker_emit_modrel_runtime`.
- `tests/link/module_rel_dll/`: acceptance oracle
  (`module_rel_dll.test` + `module_rel_dll_oracle.py`). It cross-compiles
  host EXE + plugin DLL + bad DLL with `--target x86_64-windows` on every
  host and structurally verifies entry RVA, KERNEL32 `GetModuleHandleW`
  import, exports, descriptor entry (slot in a writable section,
  zero-initialised, DIR64 relocs on both pointer fields). On Windows it also
  runs the host: phase 1 prints `host_add`/`HOST_STATE` RVAs, the plugin is
  rebuilt with those offsets (self-overlay offset fixed-point via the
  `plugin_ping` export RVA), phase 2 verifies `LoadLibraryW` attach
  resolution, call-back into the host, host-state mutation through the
  overlay, and `LoadLibraryW(bad_plugin.dll) == NULL`. It deliberately does
  not join `tests/windows-only.list` (that file is outside T532 paths, and a
  build-only-on-Linux test does not belong there).

## Blocker evidence

Snapshot build is green: `build_axiomc.py --stage 3` in `build-snap-T532`
reached `FIXED-POINT (O1) OK` (sha256 `a39bc436…`, 7991808 bytes) after
replacing deref-of-cast pointer-array accesses in the new linker code with a
`modrel_cstr_slot` helper (axiom0 subset rejects
`*(... as *const *const u8)` with `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`).
`tools/archcheck.py`: 511 files scanned, 0 violations. Snapshot smoke
(`axtest.py --compiler build/axiomc2 --smoke -j2`): TOTAL 57, PASS 52,
FAIL 0, SKIP 5. `harness_check.py`: HARNESS OK. The new oracle itself cannot
pass yet because its host/plugin builds hit the ICE below.

But compiling the smallest native program using the feature fails:

```axiom
module a
@intrinsic fn image_self() -> usize { 0 }
pub fn main() -> i32 { if image_self() != 0 { 7 } else { 1 } }
```

```
$ axiomc2 build --std-root std --target x86_64-windows -o a.exe a.ax
error[AX_ICE_INTERNAL]: internal compiler error
 --> a.ax:3:1
exit 3
```

Same for `image("kernel32.dll")`, for `--emit=obj`, for `-O0`, and for
`--target x86_64-linux`. `inspect --emit=lir` shows the intended lowering
(`v0 = fn_addr __ImageBase`) and `inspect --emit=mi` shows the LEA, so the
T532 lowering itself works; the ICE is raised earlier in the build pipeline.

Root cause: `pipe_visit_body_operands` in
`compiler/driver/stages/objemit.ax` (rvalue dispatch at lines 5017–5040)
enumerates known rvalue kinds and sets `v.unknown_kind = true` for anything
else; `pipe_mark_body_std_refs_ex` (line 5648) turns that into
`backend_report_ice(...)` = `AX_ICE_INTERNAL` at the function span.
`MIR_RVALUE_IMAGE_BASE` (kind 16, T531) is not in the enumeration and the
constant is not even imported in that file. T531 only wired the interpreter,
so no native body containing kind 16 has ever compiled.

`compiler/driver/stages/objemit.ax` is not in T532 `paths:`
(`[compiler/lir, compiler/target/x64, compiler/obj, compiler/link,
tests/link/module_rel_dll]`), so per harness rules this is reported BLOCKED
instead of silently widening scope.

## Requested unblock

Extend T532 `paths:` with `compiler/driver/stages/objemit.ax` (only file
needed for the known blocker: import `MIR_RVALUE_IMAGE_BASE` and treat it in
`pipe_visit_body_operands` as a leaf rvalue with a const operand, like
`MIR_RVALUE_LEN`/`MIR_RVALUE_DISCRIMINANT`). Further exhaustive rvalue-kind
switches may surface once bodies compile (candidates: `compiler/opt/*`,
`compiler/mir/*` compact/verify, `compiler/driver/ctm_cache.ax`); if they do,
they will be reported the same way rather than patched out of scope.

## Known design limits (to state again at completion)

- `--emit=obj` / GNU-ld runtime-object path and ELF/Linux native `image()`
  have no synthesis: `__ax_modbase$<hex>` / `__ImageBase` stay undefined
  there. Freestanding finalize is skipped.
- Descriptor `offset` field is always 0 (base-only slots; overlay offset is
  applied by addr-fn arithmetic). This differs from the 16-byte
  `{slot_rva, module_name_rva, offset}` layout sketched in SPEC-56; the
  acceptance criteria are behavioural, but the deviation should be recorded
  or the spec updated by the architect.
- A user-defined `__ax_resolve_module_bindings` keeps responsibility for
  filling the slots.
- Exporting `__ImageBase` would deref a null section in
  `pe_patch_edata_rvas`.

## Files changed

- compiler/driver/stages/objemit.ax
- compiler/lir/builder.ax
- compiler/link/import.ax
- compiler/link/linker.ax
- compiler/link/mod.ax
- tests/link/module_rel_dll/module_rel_dll.test
- tests/link/module_rel_dll/module_rel_dll_oracle.py

## Round 1 verification

- Snapshot build stage 3: FIXED-POINT (O1) OK sha256 f9e61fe18c6b13d8 (7,991,808 bytes).
- Native sample with image_self() + image("kernel32.dll"): windows -O1 and -O0 build exit 0; linux target still undefined __ImageBase (known limit above).
- axtest --filter module_rel --no-cache: TOTAL 5 PASS 5 FAIL 0 (structural oracle on Linux; real LoadLibraryW leg runs on Windows CI).
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. archcheck 511 files 0 violations. HARNESS OK.

STATUS: COMPLETE round=1