# E16.2 — Linux ELF dynamic conformance suite (T660)

Certifies epic E16.2 against `spec/SPEC-82-linux-elf-dynamic.md`: ELF64 PIE,
GOT/PLT dynamic relocations, Axiom `.so` shared objects, symbol visibility,
and bidirectional libc / C shared-library interoperability.

## How to run

```bash
python3 tools/axtest.py --filter conformance/p16/e16_2_linux_elf_dyn
```

Each oracle is also runnable directly: `python3 <oracle>.py <compiler> <root> <tmp>`.
Without a Linux runner the manifests SKIP (`skip-unless: runner linux`); a skip
is not a pass. Oracles print `NOT-CHECKED` for legs this host cannot execute
and `FINDING` for measured deviations from SPEC-82; neither counts as a pass.
Any `readelf: Error` (or Warning) output is a failure even when readelf
exits 0.

| Oracle | Scope |
|---|---|
| `pie_structure.py` | PIE `ET_DYN`, `PT_INTERP` (ld-linux), `PT_DYNAMIC`, `PT_GNU_RELRO`, `PT_GNU_STACK` non-executable, `DF_1_PIE`, `R_X86_64_RELATIVE`, no `DT_TEXTREL`, `DT_NEEDED`, readelf clean, runs |
| `shared_object.py` | Axiom `.so` (`--kind dll`): `@export` in `.dynsym`, internal symbol hidden/absent, `DT_SONAME`, called from (a) Axiom PIE, (b) `std.sys.linux_dl` dlopen/dlsym (hidden symbol not resolvable), (c) gcc C host |
| `libc_interop.py` | Axiom PIE against `gcc -shared -fPIC` C `.so` + `libc.so.6`: `puts`, `qsort` with Axiom `extern "C"` callback, `errno` via `__errno_location`, C function-pointer report |
| `binding_policy.py` | Default eager `BIND_NOW` + full RELRO vs `--lazy-plt` (no `DT_BIND_NOW`, partial RELRO); both run |

## Not verified in this suite

- Windows-host / WSL execution of the oracles (Linux host only for T660).
- GNU symbol versioning tables, `.init_array` lifecycle, static-PIE and
  TLS-GD wiring: not delivered by T659, recorded as FINDING where probed.
