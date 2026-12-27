#!/usr/bin/env python3
"""Oracle test for T528f:
  1. AX_LINK_AT_UNPLACEABLE names the source item (not `.at.text.*` / `__ax_static_*`),
     its hex address, the single reason that applies, and the remedy for that reason:
       - PE below first possible address (gives that address; following it builds ok)
       - PE past size limit (gives the last address; following it builds ok)
       - DLL placement (says an address in a DLL cannot be fixed: use an executable; no `--format bin`)
       - COFF `.obj` >= 4 GiB (says build the executable directly from the sources; no `--format bin`)
  2. JSON `data.address` and `data.image_base` are hex strings (ADR-0065 D10).
  3. JSON integer values 0x7FFFFFFF, 0x80000000, 0x1_0000_0000, -1, and i64::MIN are exact.
"""

import json
import re
import subprocess
import sys
from pathlib import Path


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)


def parse_json_stderr(res, label):
    assert res.stderr.strip(), f"{label}: empty stderr (rc={res.returncode})\nstdout={res.stdout}"
    return json.loads(res.stderr)


def make_src(addr_lit: str) -> str:
    return f"""
module at_diag_case

@at({addr_lit})
unsafe fn reset_stub() -> i32 {{
    return 7
}}

@entry
pub fn _start() -> i32 {{
    return unsafe {{ reset_stub() }}
}}
"""


def make_static_src(addr_lit: str) -> str:
    return f"""
module at_diag_static_case

@at({addr_lit})
unsafe static MAGIC_HDR: u32 = 0x12345678u32

@entry
pub fn _start() -> i32 {{
    return unsafe {{ MAGIC_HDR as i32 }}
}}
"""


JSON_INT_MODULES = [
    ("compiler.kernel.id", "compiler"),
    ("compiler.kernel.hash", "compiler"),
    ("compiler.kernel.arena", "compiler"),
    ("compiler.kernel.interner", "compiler"),
    ("compiler.source.span", "compiler"),
    ("compiler.source.manager", "compiler"),
    ("compiler.diag.code", "compiler"),
    ("compiler.diag.emitter", "compiler"),
    ("compiler.diag.format", "compiler"),
    ("compiler.diag.json", "compiler"),
]

JSON_INT_MAIN = r"""
use host_intrinsics.write
use compiler.diag.code.AX_LINK_IMAGE_TOO_LARGE
use compiler.diag.emitter.diag_sink_new
use compiler.diag.emitter.diag_sink_free
use compiler.diag.emitter.diag_sink_report
use compiler.diag.format.diag_buf_new
use compiler.diag.format.diag_buf_free
use compiler.source.manager.source_db_init
use compiler.source.manager.source_db_free

@intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }

fn sv_lit(s: str) -> StrView {
    unsafe { *(address_of(s) as *const StrView) }
}

fn make_int(key: str, v: i64) -> DiagDataEntry {
    DiagDataEntry {
        key: sv_lit(key),
        value: DiagDataValue {
            kind: DiagDataKind.Integer,
            str_val: StrView { ptr: 0 as *const u8, len: 0 },
            int_val: v,
            bool_val: false,
            list_items: 0 as *mut StrView,
            list_count: 0,
        },
    }
}

pub fn main() -> i32 {
    let mut sdb = SourceDatabase {
        arena: compiler.kernel.arena.arena_new(),
        files: 0 as *mut compiler.source.manager.SourceFile,
        files_count: 0,
        files_cap: 0,
    };
    source_db_init(mut_view(sdb));
    let mut sink = diag_sink_new();
    let mut entries: [5]DiagDataEntry = [
        make_int("i32_max", 0x7FFFFFFFi64),
        make_int("u32_hi", 0x80000000i64),
        make_int("four_gib", 0x100000000i64),
        make_int("neg_one", -1i64),
        make_int("i64_min", -9223372036854775807i64 - 1i64),
    ];
    let d = Diagnostic {
        code: DiagCode { v: AX_LINK_IMAGE_TOO_LARGE },
        severity: DiagSeverity.Error,
        message: sv_lit("json int test"),
        primary: Span { file: FileId { v: 0u32 }, start: 0u32, end: 0u32 },
        labels: 0 as *mut DiagLabel,
        label_count: 0,
        notes: 0 as *mut StrView,
        note_count: 0,
        helps: 0 as *mut StrView,
        help_count: 0,
        fixes: 0 as *mut DiagFix,
        fix_count: 0,
        data: unsafe { address_of(entries[0]) as *mut DiagDataEntry },
        data_count: 5,
    };
    diag_sink_report(mut_view(sink), view(d));
    let mut buf = diag_buf_new();
    ax_diag_render_json(view(sink), view(sdb), mut_view(buf));
    let _ = unsafe { write(1i64, buf.ptr as *const u8, buf.len) };
    diag_buf_free(mut_view(buf));
    diag_sink_free(mut_view(sink));
    source_db_free(mut_view(sdb));
    0
}
"""


def build_json_int_driver(root: Path) -> str:
    sys.path.insert(0, str(root / "tests" / "selfhost"))
    import bundle_common as bc  # noqa: E402
    prelude = bc.build_prelude_text(include_sym_pad=True, sym_pad_count=400, include_std_sys=True, root=str(root))
    mods = bc.assemble_compiler_modules(JSON_INT_MODULES, root=str(root))
    return prelude + "\n" + mods + "\n" + JSON_INT_MAIN


def main() -> int:
    compiler = Path(sys.argv[1]).resolve()
    tmp = Path(sys.argv[2]).resolve()
    root = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    # 1. PE below first possible address -> follow remedy -> build succeeds
    src_below = tmp / "below.ax"
    src_below.write_text(make_src("0x1_4000_0000usize"), encoding="utf-8")
    r_below = run([str(compiler), "build", "--profile", "freestanding", "--json", "-o", str(tmp / "below.exe"), str(src_below)], cwd=root)
    assert r_below.returncode == 1, f"below: expected rc=1, got {r_below.returncode}\n{r_below.stderr}"
    j_below = parse_json_stderr(r_below, "below")
    assert len(j_below["diagnostics"]) == 1, f"below: {j_below}"
    d0 = j_below["diagnostics"][0]
    assert d0["code"] == "AX_LINK_AT_UNPLACEABLE", d0
    assert d0["data"]["symbol"] == "reset_stub", d0["data"]
    assert d0["data"]["address"] == "0x140000000", d0["data"]
    assert isinstance(d0["data"]["image_base"], str) and d0["data"]["image_base"].startswith("0x"), d0["data"]
    msg = d0["message"]
    assert "reset_stub" in msg and ".at.text." not in msg, msg
    assert "0x140000000" in msg, msg
    assert "below the first possible PE image address" in msg, msg
    assert "--format bin" in msg, msg
    m_first = re.search(r"use (0x[0-9a-f]+) or higher", msg)
    assert m_first, f"below: remedy missing first address: {msg}"
    first_addr = m_first.group(1)
    src_below_fix = tmp / "below_fix.ax"
    src_below_fix.write_text(make_src(f"{first_addr}usize"), encoding="utf-8")
    r_below_fix = run([str(compiler), "build", "--profile", "freestanding", "-o", str(tmp / "below_fix.exe"), str(src_below_fix)], cwd=root)
    assert r_below_fix.returncode == 0, f"below remedy {first_addr} failed: rc={r_below_fix.returncode}\n{r_below_fix.stderr}"

    # 2. PE past image size limit -> follow remedy -> build succeeds
    src_past = tmp / "past.ax"
    src_past.write_text(make_src("0x1_c000_0000usize"), encoding="utf-8")
    r_past = run([str(compiler), "build", "--profile", "freestanding", "--json", "-o", str(tmp / "past.exe"), str(src_past)], cwd=root)
    assert r_past.returncode == 1, f"past: expected rc=1, got {r_past.returncode}\n{r_past.stderr}"
    j_past = parse_json_stderr(r_past, "past")
    d1 = j_past["diagnostics"][0]
    assert d1["code"] == "AX_LINK_AT_UNPLACEABLE", d1
    assert d1["data"]["symbol"] == "reset_stub", d1["data"]
    assert d1["data"]["address"] == "0x1c0000000", d1["data"]
    assert isinstance(d1["data"]["image_base"], str) and d1["data"]["image_base"].startswith("0x"), d1["data"]
    msg1 = d1["message"]
    assert "reset_stub" in msg1 and ".at.text." not in msg1, msg1
    assert "past the PE image size limit" in msg1, msg1
    assert "--format bin" in msg1, msg1
    m_last = re.search(r"use (0x[0-9a-f]+) or lower", msg1)
    assert m_last, f"past: remedy missing last address: {msg1}"
    last_addr = m_last.group(1)
    src_past_fix = tmp / "past_fix.ax"
    src_past_fix.write_text(make_src(f"{last_addr}usize"), encoding="utf-8")
    r_past_fix = run([str(compiler), "build", "--profile", "freestanding", "-o", str(tmp / "past_fix.exe"), str(src_past_fix)], cwd=root)
    assert r_past_fix.returncode == 0, f"past remedy {last_addr} failed: rc={r_past_fix.returncode}\n{r_past_fix.stderr}"

    # 3. DLL placement (freestanding) -> no `--format bin`, follow remedy (build exe) -> succeeds
    src_dll = tmp / "dll_pin.ax"
    src_dll.write_text(make_src("0x1_4001_0000usize"), encoding="utf-8")
    r_dll = run([str(compiler), "build", "--profile", "freestanding", "--kind", "dll", "--json", "-o", str(tmp / "dll_pin.dll"), str(src_dll)], cwd=root)
    assert r_dll.returncode == 1, f"dll: expected rc=1, got {r_dll.returncode}\n{r_dll.stderr}"
    j_dll = parse_json_stderr(r_dll, "dll")
    d2 = j_dll["diagnostics"][0]
    assert d2["code"] == "AX_LINK_AT_UNPLACEABLE", d2
    assert d2["data"]["symbol"] == "reset_stub", d2["data"]
    assert d2["data"]["address"] == "0x140010000", d2["data"]
    msg2 = d2["message"]
    assert "an address in a DLL cannot be fixed" in msg2, msg2
    assert "use an executable" in msg2, msg2
    assert "--format bin" not in msg2, msg2
    r_dll_fix = run([str(compiler), "build", "--profile", "freestanding", "-o", str(tmp / "dll_pin.exe"), str(src_dll)], cwd=root)
    assert r_dll_fix.returncode == 0, f"dll remedy failed: rc={r_dll_fix.returncode}\n{r_dll_fix.stderr}"

    # 4. COFF `.obj` >= 4 GiB with a pinned static (tests stripping `.at.data.__ax_static_<id>_`)
    src_obj = tmp / "obj_wide.ax"
    src_obj.write_text(make_static_src("0x1_5000_0000usize"), encoding="utf-8")
    r_obj = run([str(compiler), "build", "--profile", "freestanding", "--emit", "obj", "--json", "-o", str(tmp / "obj_wide.obj"), str(src_obj)], cwd=root)
    assert r_obj.returncode == 1, f"obj: expected rc=1, got {r_obj.returncode}\n{r_obj.stderr}"
    j_obj = parse_json_stderr(r_obj, "obj")
    d3 = j_obj["diagnostics"][0]
    assert d3["code"] == "AX_LINK_AT_UNPLACEABLE", d3
    assert d3["data"]["symbol"] == "MAGIC_HDR", d3["data"]
    assert d3["data"]["address"] == "0x150000000", d3["data"]
    assert d3["data"]["image_base"] == "0x0", d3["data"]
    msg3 = d3["message"]
    assert "MAGIC_HDR" in msg3 and "__ax_static_" not in msg3 and ".at.data." not in msg3, msg3
    assert "build the executable directly from the sources" in msg3, msg3
    assert "--format bin" not in msg3, msg3
    r_obj_fix = run([str(compiler), "build", "--profile", "freestanding", "-o", str(tmp / "obj_wide.exe"), str(src_obj)], cwd=root)
    assert r_obj_fix.returncode == 0, f"obj remedy failed: rc={r_obj_fix.returncode}\n{r_obj_fix.stderr}"

    # 5. JSON 64-bit integer formatting test
    drv_src = tmp / "json_ints.ax"
    drv_src.write_text(build_json_int_driver(root), encoding="utf-8", newline="\n")
    drv_exe = tmp / "json_ints.exe"
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []
    r_build_drv = run([str(compiler), "build"] + std_args + ["-o", str(drv_exe), str(drv_src)], cwd=root)
    assert r_build_drv.returncode == 0, f"json_ints build failed: rc={r_build_drv.returncode}\n{r_build_drv.stderr}"
    r_drv = run([str(drv_exe)], cwd=root)
    assert r_drv.returncode == 0, f"json_ints run failed: rc={r_drv.returncode}\n{r_drv.stderr}"
    j_int = json.loads(r_drv.stdout)
    data = j_int["diagnostics"][0]["data"]
    assert data["i32_max"] == 0x7FFFFFFF, data
    assert data["u32_hi"] == 0x80000000, data
    assert data["four_gib"] == 0x100000000, data
    assert data["neg_one"] == -1, data
    assert data["i64_min"] == -9223372036854775808, data

    print("AT-DIAGNOSTICS ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
