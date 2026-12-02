#!/usr/bin/env python3
"""T504b: GNU `ld` cross-link regression for the T504 programs (ADR-0034 section 4 OI-07b, SPEC-26 AXS-WLIB-032).

The generic oracle `tests/link/dll/gnu_ld_run_oracle.py` cross-links every native `tests/run` program; this wrapper restricts
the same check to the programs T504 added (which the T504 gate did not link with GNU `ld`) plus the small programs in this
directory, so a regression names its program immediately and runs in about a minute:

  B1  a program that defines an `extern "C" fn` and uses it (called, or only as a value) must emit direct references to the
      defined symbol, never an `__imp_<fn>` DLL import (the object would not link with any standard linker);
  B2  a dynamic `@addr(base + off)` placement must not depend on the self linker's image layout.

For every program the `--emit=obj` object is linked with `ld -m i386pep` against `axiom_rt.obj` and the MinGW import libraries;
the GNU-linked image must produce the same exit code, stdout and stderr as the self-linked PE and the program's declared
`// stdout:`. The object itself must have no `__imp_<fn>` reference for a function the program defines.

usage: gnu_ld_t504_oracle.py <compiler> <tmp_dir> <repo_root>
"""

import importlib.util
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

# Programs of tests/run that T504 added (B1: callbacks; B2: dynamic base+offset overlays).
T504_RUN_PROGRAMS = [
    "ffi/callback_qsort.ax",
    "ffi/callback_reentrant.ax",
    "ffi/opaque_handle.ax",
    "unsafe/addr_native/dynamic_base_offset.ax",
    "unsafe/addr_native/qa_overlay_loop.ax",
    "unsafe/addr_native/qa_text_overlay_intact.ax",
    "unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax",
]


def load_oracle(repo_root: Path):
    path = repo_root / "tests" / "link" / "dll" / "gnu_ld_run_oracle.py"
    spec = importlib.util.spec_from_file_location("gnu_ld_run_oracle_mod", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def coff_symbols(obj_bytes: bytes):
    """(name, section_number, storage_class) for every symbol of a COFF object."""
    _m, _ns, _ts, symtab_off, num_syms, _opt, _ch = struct.unpack_from("<HHIIIHH", obj_bytes, 0)
    strtab_off = symtab_off + num_syms * 18
    out = []
    idx = 0
    while idx < num_syms:
        rec = symtab_off + idx * 18
        raw = obj_bytes[rec : rec + 8]
        _v, sec, _t, scl, aux = struct.unpack_from("<IhHBB", obj_bytes, rec + 8)
        zeros, off = struct.unpack("<II", raw)
        if zeros == 0:
            end = obj_bytes.find(b"\x00", strtab_off + off)
            name = obj_bytes[strtab_off + off : end].decode("utf-8", "replace")
        else:
            name = raw.rstrip(b"\x00").decode("utf-8", "replace")
        out.append((name, sec, scl))
        idx += 1 + aux
    return out


def main() -> int:
    if len(sys.argv) < 4:
        print("usage: gnu_ld_t504_oracle.py <compiler> <tmp_dir> <repo_root>", file=sys.stderr)
        return 2
    compiler = os.path.abspath(sys.argv[1])
    tmp_dir = Path(os.path.abspath(sys.argv[2]))
    repo_root = Path(os.path.abspath(sys.argv[3]))
    std_root = repo_root / "std"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    orc = load_oracle(repo_root)
    axtest = orc.load_axtest_module(repo_root)
    ld_tool = orc.require_tool("ld")
    gcc_tool = orc.require_tool("gcc")
    lib_dirs = orc.find_mingw_lib_dirs(gcc_tool, ld_tool)
    L_args = []
    for d in lib_dirs:
        L_args += ["-L", d]
    has_sync = any((Path(d) / "libsynchronization.a").is_file() for d in lib_dirs)

    def run(cmd, timeout=120):
        return subprocess.run(cmd, capture_output=True, timeout=timeout, cwd=str(repo_root))

    # axiom_rt.obj
    rt_obj = tmp_dir / "axiom_rt.obj"
    r = run([compiler, "build", "--rt-obj", str(rt_obj)], 30)
    if r.returncode != 0 or not rt_obj.is_file():
        print(f"FAIL --rt-obj: {r.stderr.decode('utf-8', 'replace')}")
        return 1

    # Host providers (heap/io/...), the same set the generic oracle links.
    win = std_root / "sys" / "windows"
    specs = [
        ("heap", [win / "heap.ax"]),
        ("io", [win / "io.ax"]),
        ("fs", [win / "fs.ax"]),
        ("process", [win / "process.ax"]),
        ("time", [win / "time.ax"]),
        ("iocp", [win / "iocp.ax"]),
        ("thread", [win / "thread.ax", win / "fiber.ax"]),
        ("fiber", [win / "fiber.ax", win / "thread.ax"]),
    ]
    prov_dir = tmp_dir / "prov"
    prov_dir.mkdir(exist_ok=True)
    objs = []
    for name, srcs in specs:
        o = prov_dir / f"{name}.obj"
        r = run([compiler, "build", "--std-root", str(std_root), "--emit=obj", "-o", str(o), *map(str, srcs)], 60)
        if r.returncode != 0 or not o.is_file():
            print(f"FAIL host provider {name}: {r.stderr.decode('utf-8', 'replace')}")
            return 1
        objs.append(o)
    host_lib = tmp_dir / "axiom_host_rt.lib"
    r = run([compiler, "build", "--kind", "lib", "-o", str(host_lib), *map(str, objs)], 60)
    if r.returncode != 0 or not host_lib.is_file():
        print(f"FAIL host lib: {r.stderr.decode('utf-8', 'replace')}")
        return 1

    tests = []
    run_dir = repo_root / "tests" / "run"
    wanted = {p for p in T504_RUN_PROGRAMS}
    for t in axtest.discover(run_dir):
        if t.id in wanted:
            tests.append(t)
    missing = wanted - {t.id for t in tests}
    if missing:
        print(f"FAIL programs missing from tests/run: {sorted(missing)}")
        return 1
    own_dir = repo_root / "tests" / "link" / "gnu_ld_t504"
    for t in axtest.discover(own_dir):
        if t.kind == "run" and not t.errors:
            tests.append(t)

    failures = []
    for idx, t in enumerate(tests):
        case = tmp_dir / f"case{idx:02d}"
        case.mkdir(exist_ok=True)
        try:
            inp = str(Path(t.input).resolve().relative_to(repo_root.resolve()).as_posix())
        except ValueError:
            inp = str(t.input)
        flags = ["--std-root", "std", *list(t.flags)]
        self_exe = case / "self.exe"
        prog_obj = case / "prog.obj"
        gnu_exe = case / "gnu.exe"
        label = t.id
        r = run([compiler, "build", *flags, "-o", str(self_exe), inp], 120)
        if r.returncode != 0:
            failures.append(f"{label}: self build failed: {r.stderr.decode('utf-8', 'replace')[:300]}")
            continue
        r = run([compiler, "build", *flags, "--emit=obj", "-o", str(prog_obj), inp], 120)
        if r.returncode != 0:
            failures.append(f"{label}: --emit=obj failed: {r.stderr.decode('utf-8', 'replace')[:300]}")
            continue
        syms = coff_symbols(prog_obj.read_bytes())
        defined = {n for n, sec, _c in syms if sec > 0}
        undefined = {n for n, sec, scl in syms if sec == 0 and scl == 2}
        leaked = sorted(n for n in undefined if n.startswith("__imp_") and n[6:] in defined)
        if leaked:
            failures.append(f"{label}: object imports functions it defines itself: {leaked}")
            continue
        ld_cmd = [
            ld_tool, "-m", "i386pep", "--subsystem", "console", "-e", "axiom_start",
            *orc.extract_ld_stack_args(t.flags),
            str(prog_obj), str(rt_obj), str(host_lib), *L_args,
            "-lkernel32", "-lshell32", "-lmsvcrt", "-luser32", "-ladvapi32", "-lws2_32", "-lbcrypt",
            *(["-lsynchronization"] if has_sync else []),
            "-o", str(gnu_exe),
        ]
        r = run(ld_cmd, 120)
        if r.returncode != 0 or not gnu_exe.is_file():
            failures.append(f"{label}: GNU ld failed: {r.stderr.decode('utf-8', 'replace')[:400]}")
            continue
        env = dict(os.environ)
        env.setdefault("AXIOM_STD", "std")
        a = subprocess.run([str(self_exe)], capture_output=True, timeout=60, cwd=str(repo_root), env=env)
        g = subprocess.run([str(gnu_exe)], capture_output=True, timeout=60, cwd=str(repo_root), env=env)
        exp_rc = t.exit_code if t.exit_code is not None else 0
        if a.returncode != exp_rc:
            failures.append(f"{label}: self.exe rc={a.returncode:#x} != expected {exp_rc}")
        elif (g.returncode, g.stdout, g.stderr) != (a.returncode, a.stdout, a.stderr):
            failures.append(
                f"{label}: gnu.exe rc={g.returncode & 0xFFFFFFFF:#x} out={g.stdout[:80]!r} != "
                f"self.exe rc={a.returncode:#x} out={a.stdout[:80]!r}"
            )
        elif t.stdout is not None and a.stdout != t.stdout:
            failures.append(f"{label}: stdout {a.stdout!r} != declared {t.stdout!r}")
        shutil.rmtree(case, ignore_errors=True)

    if failures:
        print(f"{len(failures)}/{len(tests)} T504 GNU ld cross-link cases failed:")
        for f in failures:
            print("  " + f)
        return 1
    print(f"GNU-LD-T504-ORACLE ok ({len(tests)} programs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
