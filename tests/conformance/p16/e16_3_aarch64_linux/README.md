# E16.3 AArch64 Linux conformance (T664)

Certifies SPEC-83 exit criteria via `e16_3_conformance_oracle.py`:
independent a64_as_diff encoding check against a real assembler
(or stored reference words), encoding/ELF golden probe, AAPCS64/isel probe, differential program
(interp vs x86_64 native), and an `aarch64-linux` ELF64 `EM_AARCH64`
artifact executed under `qemu-aarch64` when available. Legs the host
cannot execute print `NOT-CHECKED`, never counted as a pass.
