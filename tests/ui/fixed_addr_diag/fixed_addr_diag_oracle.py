#!/usr/bin/env python3
"""Oracle test for T528f: AX_UNSAFE_MISALIGNED_AT reports data.address as a hex string (ADR-0065 D10)."""

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    compiler = Path(sys.argv[1]).resolve()
    tmp = Path(sys.argv[2]).resolve()
    root = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    src = tmp / "misaligned.ax"
    src.write_text(
        """module bad_at
@at(0x4000_1002usize)
unsafe static mut BAD_REG: u32

@entry
pub fn _start() -> i32 {
    return 0
}
""",
        encoding="utf-8",
    )
    r = subprocess.run(
        [str(compiler), "check", "--profile", "freestanding", "--json", str(src)],
        cwd=root,
        text=True,
        capture_output=True,
    )
    assert r.returncode == 1, f"expected rc=1, got {r.returncode}\nstderr={r.stderr}"
    j = json.loads(r.stderr)
    d = j["diagnostics"][0]
    assert d["code"] == "AX_UNSAFE_MISALIGNED_AT", d
    assert d["data"]["address"] == "0x40001002", d["data"]
    assert isinstance(d["data"]["required_align"], int) and d["data"]["required_align"] == 4, d["data"]
    print("FIXED-ADDR-DIAG ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
