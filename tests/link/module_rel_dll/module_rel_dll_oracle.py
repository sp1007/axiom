#!/usr/bin/env python3
"""T532 oracle: load-time module-relative bindings in native PE images.

Builds a host EXE and a plugin DLL binding `image("host.exe") + off` and
`image_self() + off`, plus a bad DLL binding `"missing_mod.dll"`, always with
`--target x86_64-windows` so the structural checks run on every host. On
Windows the host is also executed: it prints the RVAs of its exported-by-
address function/static, loads the plugin with LoadLibraryW, calls its
export (which calls back into the host and mutates host state through the
overlays), and verifies LoadLibraryW returns NULL for the bad DLL.
"""
import os
import struct
import subprocess
import sys
from pathlib import Path


class ValidationError(Exception):
    pass


def run(cmd, cwd=None, expect_rc=0):
    res = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if expect_rc is not None and res.returncode != expect_rc:
        raise ValidationError(
            f"command {cmd!r} exited {res.returncode}, expected {expect_rc}\n"
            f"stdout: {res.stdout!r}\nstderr: {res.stderr!r}"
        )
    return res


# --- minimal PE32+ parsing (struct only, no external tools) ---

class Pe:
    def __init__(self, path):
        self.data = Path(path).read_bytes()
        if self.data[:2] != b"MZ":
            raise ValidationError(f"{path}: missing MZ")
        pe_off = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValidationError(f"{path}: missing PE signature")
        coff = pe_off + 4
        self.num_sections = struct.unpack_from("<H", self.data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", self.data, coff + 16)[0]
        opt = coff + 20
        if struct.unpack_from("<H", self.data, opt)[0] != 0x20B:
            raise ValidationError(f"{path}: not PE32+")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        self.entry_rva = struct.unpack_from("<I", self.data, opt + 16)[0]
        self.dirs = []
        for i in range(16):
            rva, size = struct.unpack_from("<II", self.data, opt + 112 + i * 8)
            self.dirs.append((rva, size))
        self.sections = []
        sec = opt + opt_size
        for i in range(self.num_sections):
            off = sec + i * 40
            name = self.data[off:off + 8].split(b"\0")[0].decode("ascii", "replace")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, off + 8)
            chars = struct.unpack_from("<I", self.data, off + 36)[0]
            self.sections.append({
                "name": name, "vsize": vsize, "vaddr": vaddr,
                "raw_size": raw_size, "raw_ptr": raw_ptr, "chars": chars,
            })

    def rva_to_off(self, rva):
        for s in self.sections:
            span = max(s["vsize"], s["raw_size"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                return s["raw_ptr"] + (rva - s["vaddr"])
        raise ValidationError(f"RVA {rva:#x} not in any section")

    def section_of(self, rva):
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["raw_size"]):
                return s
        return None

    def cstr(self, rva):
        off = self.rva_to_off(rva)
        end = self.data.index(b"\0", off)
        return self.data[off:end].decode("ascii", "replace")

    def exports(self):
        rva, _size = self.dirs[0]
        out = {}
        if rva == 0:
            return out
        off = self.rva_to_off(rva)
        _chars, _ts, _maj, _min, _name, _base, nfunc, nname, addr_funcs, addr_names, addr_ords = \
            struct.unpack_from("<IIHHIIIII", self.data, off)[:11] if False else \
            struct.unpack_from("<IIHHIIIIIII", self.data, off)
        funcs = [struct.unpack_from("<I", self.data, self.rva_to_off(addr_funcs) + i * 4)[0]
                 for i in range(nfunc)]
        for i in range(nname):
            name_rva = struct.unpack_from("<I", self.data, self.rva_to_off(addr_names) + i * 4)[0]
            ordinal = struct.unpack_from("<H", self.data, self.rva_to_off(addr_ords) + i * 2)[0]
            out[self.cstr(name_rva)] = funcs[ordinal]
        return out

    def imports(self):
        rva, _size = self.dirs[1]
        out = {}
        if rva == 0:
            return out
        off = self.rva_to_off(rva)
        while True:
            oft, _ts, _fwd, name_rva, ft = struct.unpack_from("<IIIII", self.data, off)
            if oft == 0 and name_rva == 0 and ft == 0:
                break
            dll = self.cstr(name_rva)
            thunk_rva = oft if oft != 0 else ft
            fns = []
            i = 0
            while True:
                val = struct.unpack_from("<Q", self.data, self.rva_to_off(thunk_rva) + i * 8)[0]
                if val == 0:
                    break
                if not (val >> 63):
                    fns.append(self.cstr(val + 2))
                i += 1
            out[dll] = fns
            off += 20
        return out

    def reloc_rvas(self):
        rva, size = self.dirs[5]
        out = set()
        if rva == 0:
            return out
        off = self.rva_to_off(rva)
        end = off + size
        while off + 8 <= end:
            page, block = struct.unpack_from("<II", self.data, off)
            if block < 8:
                break
            for i in range((block - 8) // 2):
                entry = struct.unpack_from("<H", self.data, off + 8 + i * 2)[0]
                if entry >> 12 == 10:  # DIR64
                    out.add(page + (entry & 0xFFF))
            off += block
        return out

    def find_utf16(self, text):
        needle = text.encode("utf-16-le") + b"\0\0"
        idx = self.data.find(needle)
        if idx < 0:
            return None
        for s in self.sections:
            if s["raw_ptr"] <= idx < s["raw_ptr"] + s["raw_size"]:
                return s["vaddr"] + (idx - s["raw_ptr"])
        return None

    def descriptor_for(self, module_name):
        """Find a 24-byte {slot_ptr, name_ptr, offset} descriptor whose name_ptr
        points at the UTF-16 module name; return (desc_rva, slot_rva, offset)."""
        name_rva = self.find_utf16(module_name)
        if name_rva is None:
            raise ValidationError(f"UTF-16 module name {module_name!r} not found in image")
        want_name = self.image_base + name_rva
        for s in self.sections:
            for pos in range(s["raw_ptr"], s["raw_ptr"] + s["raw_size"] - 24, 8):
                slot_ptr, name_ptr, offset = struct.unpack_from("<QQQ", self.data, pos)
                if name_ptr == want_name:
                    desc_rva = s["vaddr"] + (pos - s["raw_ptr"])
                    return desc_rva, slot_ptr - self.image_base, offset
        raise ValidationError(f"no descriptor entry points at {module_name!r}")


HOST_SRC = """\
module host

@intrinsic fn image_self() -> usize { 0 }
@intrinsic fn fn_addr<F>(f: F) -> usize { 0 }
@intrinsic fn static_addr<S>(s: S) -> usize { 0 }
@intrinsic pub unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }
@intrinsic pub unsafe fn address_of_mut<T>(val: T) -> *mut T { 0 as *mut T }

@link("kernel32")
extern "system" {
    fn LoadLibraryW(name: *const u16) -> usize;
    fn GetProcAddress(hmod: usize, name: *const u8) -> usize;
}

@repr(C)
struct HostState {
    gold: i32,
    player_count: i32,
}

pub extern "C" fn host_add(a: i32, b: i32) -> i32 { a + b }

static mut HOST_STATE: HostState = HostState { gold: 40i32, player_count: 3i32 };
static PLUGIN_W: [11]u16 = [112u16, 108u16, 117u16, 103u16, 105u16, 110u16, 46u16, 100u16, 108u16, 108u16, 0u16];
static BAD_W: [15]u16 = [98u16, 97u16, 100u16, 95u16, 112u16, 108u16, 117u16, 103u16, 105u16, 110u16, 46u16, 100u16, 108u16, 108u16, 0u16];

@repr(C)
struct RawStr {
    ptr: *const u8,
    len_bytes: usize,
}

unsafe fn str_cptr(s: Str) -> *const u8 {
    let rs = *(address_of(s) as *const RawStr);
    rs.ptr
}

pub fn main() -> i32 {
    print("FN_RVA ");
    print_int((fn_addr(host_add) - image_self()) as i64);
    print("\\nSTATE_RVA ");
    print_int((static_addr(HOST_STATE) - image_self()) as i64);
    print("\\n");
    unsafe {
        let h = LoadLibraryW(address_of(PLUGIN_W[0]));
        if h == 0 {
            print("NO_PLUGIN\\n");
            return 10;
        }
        let p = GetProcAddress(h, str_cptr("plugin_run\\0"));
        if p == 0 {
            print("NO_EXPORT\\n");
            return 11;
        }
        let run_fn = *(address_of(p) as *const extern "C" fn(i32) -> i32);
        let v = run_fn(40i32);
        print("PLUGIN_RET ");
        print_int(v as i64);
        print("\\nGOLD ");
        print_int(HOST_STATE.gold as i64);
        print("\\n");
        let bad = LoadLibraryW(address_of(BAD_W[0]));
        if bad != 0 {
            print("BAD_LOADED\\n");
            return 12;
        }
        print("BAD_NULL\\n");
        // plugin_run(40) = host_add(40,2)=42 + gold(41 after increment)
        // + self_ping(0)=1 -> 84.
        if v == 84 && HOST_STATE.gold == 41i32 && HOST_STATE.player_count == 3i32 {
            42
        } else {
            13
        }
    }
}
"""


def plugin_src(fn_off, state_off, self_off):
    return f"""\
module plugin

@intrinsic fn image(name: Str) -> usize {{ 0 }}
@intrinsic fn image_self() -> usize {{ 0 }}

@repr(C)
struct HostState {{
    gold: i32,
    player_count: i32,
}}

@at(image("host.exe") + 0x{fn_off:08x}usize) unsafe extern "C" fn host_add(a: i32, b: i32) -> i32;
@at(image("host.exe") + 0x{state_off:08x}usize) unsafe static mut HOST_STATE: HostState;
@at(image_self() + 0x{self_off:08x}usize) unsafe extern "C" fn self_ping(x: i32) -> i32;

@export
pub extern "C" fn plugin_ping(x: i32) -> i32 {{ x + 1 }}

@export
pub extern "C" fn plugin_run(x: i32) -> i32 {{
    unsafe {{
        let v = host_add(x, 2i32);
        HOST_STATE.gold = HOST_STATE.gold + 1i32;
        v + HOST_STATE.gold + self_ping(0i32)
    }}
}}
"""


BAD_SRC = """\
module bad_plugin

@intrinsic fn image(name: Str) -> usize { 0 }

@at(image("missing_mod.dll") + 0x1000usize) unsafe extern "C" fn nope(a: i32) -> i32;

@export
pub extern "C" fn bad_run(x: i32) -> i32 { unsafe { nope(x) } }
"""


def build(compiler, std_root, kind, out, src):
    run([compiler, "build", "--std-root", str(std_root), "--target", "x86_64-windows",
         "--kind", kind, "-o", str(out), str(src)])


def check_dll_structure(dll_path, module_name, export_name):
    pe = Pe(dll_path)
    if pe.entry_rva == 0:
        raise ValidationError(f"{dll_path}: DllMain entry RVA is 0")
    imports = pe.imports()
    kernel = None
    for dll, fns in imports.items():
        if dll.lower() == "kernel32.dll":
            kernel = fns
    if kernel is None or "GetModuleHandleW" not in kernel:
        raise ValidationError(f"{dll_path}: KERNEL32 GetModuleHandleW import missing: {imports!r}")
    exports = pe.exports()
    if export_name not in exports:
        raise ValidationError(f"{dll_path}: export {export_name} missing: {exports!r}")
    desc_rva, slot_rva, offset = pe.descriptor_for(module_name)
    if offset != 0:
        raise ValidationError(f"{dll_path}: descriptor offset {offset} != 0")
    slot_sec = pe.section_of(slot_rva)
    if slot_sec is None or not (slot_sec["chars"] & 0x80000000):
        raise ValidationError(f"{dll_path}: slot RVA {slot_rva:#x} not in a writable section")
    slot_val = struct.unpack_from("<Q", pe.data, pe.rva_to_off(slot_rva))[0]
    if slot_val != 0:
        raise ValidationError(f"{dll_path}: slot not zero-initialised on disk: {slot_val:#x}")
    # T533b: the __ax_modbase stub must be `mov rax,[rip+slot]; ret` (8 bytes:
    # 48 8B 05 disp32 C3) with rip+7+disp == slot_rva. A 7-byte stub let the
    # REL32 patch overwrite the ret and crashed the host on Windows.
    stub_found = False
    for s in pe.sections:
        if not (s["chars"] & 0x20000000):  # MEM_EXECUTE
            continue
        for pos in range(s["raw_ptr"], s["raw_ptr"] + s["raw_size"] - 8):
            if pe.data[pos:pos + 3] == b"\x48\x8b\x05" and pe.data[pos + 7] == 0xC3:
                disp = struct.unpack_from("<i", pe.data, pos + 3)[0]
                stub_rva = s["vaddr"] + (pos - s["raw_ptr"])
                if stub_rva + 7 + disp == slot_rva:
                    stub_found = True
    if not stub_found:
        raise ValidationError(
            f"{dll_path}: no intact mov-rax/ret modbase stub targeting slot {slot_rva:#x}")
    relocs = pe.reloc_rvas()
    for field_rva in (desc_rva, desc_rva + 8):
        if field_rva not in relocs:
            raise ValidationError(
                f"{dll_path}: descriptor field RVA {field_rva:#x} has no DIR64 reloc")
    return pe


def main():
    compiler, tmp, root = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    std_root = root / "std"
    tmp.mkdir(parents=True, exist_ok=True)
    windows = os.name == "nt"

    host_ax = tmp / "host.ax"
    host_ax.write_text(HOST_SRC, encoding="utf-8")
    host_exe = tmp / "host.exe"
    build(compiler, std_root, "exe", host_exe, host_ax)

    fn_off, state_off = 0x1000, 0x4000
    if windows:
        # Phase 1: plugin absent; host prints the real RVAs of host_add/HOST_STATE.
        res = run([str(host_exe)], cwd=str(tmp), expect_rc=10)
        out = res.stdout.decode("utf-8", "replace")
        for line in out.splitlines():
            if line.startswith("FN_RVA "):
                fn_off = int(line.split()[1])
            elif line.startswith("STATE_RVA "):
                state_off = int(line.split()[1])
        if "NO_PLUGIN" not in out:
            raise ValidationError(f"phase-1 host output unexpected: {out!r}")

    # Plugin with a placeholder self offset; learn plugin_ping's RVA from the
    # export table, then rebuild with the real offset (immediate-only change,
    # so the layout is stable; iterate to a fixed point to be safe).
    plugin_ax = tmp / "plugin.ax"
    plugin_dll = tmp / "plugin.dll"
    self_off = 0x2000
    for _ in range(4):
        plugin_ax.write_text(plugin_src(fn_off, state_off, self_off), encoding="utf-8")
        build(compiler, std_root, "dll", plugin_dll, plugin_ax)
        ping_rva = Pe(plugin_dll).exports().get("plugin_ping")
        if ping_rva is None:
            raise ValidationError("plugin_ping export missing")
        if ping_rva == self_off:
            break
        self_off = ping_rva
    else:
        raise ValidationError("plugin_ping RVA did not reach a fixed point")

    bad_ax = tmp / "bad_plugin.ax"
    bad_ax.write_text(BAD_SRC, encoding="utf-8")
    bad_dll = tmp / "bad_plugin.dll"
    build(compiler, std_root, "dll", bad_dll, bad_ax)

    check_dll_structure(plugin_dll, "host.exe", "plugin_run")
    check_dll_structure(bad_dll, "missing_mod.dll", "bad_run")

    if windows:
        # Phase 2: plugin resolves host.exe + self at attach; bad DLL fails.
        res = run([str(host_exe)], cwd=str(tmp), expect_rc=42)
        out = res.stdout.decode("utf-8", "replace")
        for marker in ("PLUGIN_RET 84", "GOLD 41", "BAD_NULL"):
            if marker not in out:
                raise ValidationError(f"phase-2 host output missing {marker!r}: {out!r}")
    else:
        print("note: PE execution skipped (not Windows); structural checks only",
              file=sys.stderr)

    print("MODULE-REL-DLL ok")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValidationError as e:
        print(f"MODULE-REL-DLL FAIL: {e}", file=sys.stderr)
        sys.exit(1)
