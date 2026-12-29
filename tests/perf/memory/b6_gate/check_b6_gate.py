"""T793: the B6 regression gate of tools/memgate.py. usage: check_b6_gate.py <repo_root> <tmp_dir> (no compiler).

The real caps.json / baseline.json / corpus.json with measurements read from synthetic build logs (`--only` B5 + B6):
pass at the baseline; a 200 MB cap fails; a baseline lowered by 20 % fails; B5 at 980 MB prints the WARN (and passes);
a B6 that cannot be measured (log without a peak, no bundle) fails; the wall ratio never fails.
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

B5, B6 = "b5_selfbuild_O1", "b6_selfbuild_low_memory"


def expect(cond, msg):
    if not cond:
        sys.exit("b6-gate: " + msg)


def log_line(mb, wall):
    return "STAGE2 (O1) OK: x [dir=x] (1 bytes, sha256=a, wall=%.2fs, peak_ws=%.1fMB, peak_commit=%.1fMB)\n" % (wall, mb, mb)


def main():
    root, tmp = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    tmp.mkdir(parents=True, exist_ok=True)
    mem = root / "tests" / "perf" / "memory"
    caps = json.loads((mem / "caps.json").read_text(encoding="utf-8"))
    base = json.loads((mem / "baseline.json").read_text(encoding="utf-8"))
    corpus = json.loads((mem / "corpus.json").read_text(encoding="utf-8"))
    expect(any(w["id"] == B6 and w["tier"] == "full" for w in corpus["workloads"]), "B6 is not in corpus full")
    expect(caps["milestones"]["M2"].get(B6, {}).get("rss_mb", 1e9) <= 512, "the 512 MB B6 cap is missing or relaxed")
    b6_base = base["workloads"][B6]["rss_mb"]
    expect(0 < b6_base <= 512, "no B6 baseline below the cap")

    def gate(b5_mb, b6_mb, caps_doc=None, base_doc=None, b6_wall=800.0, args=()):
        files = {"b5.log": log_line(b5_mb, 500.0), "b6.log": log_line(b6_mb, b6_wall),
                 "caps.json": json.dumps(caps_doc or caps), "base.json": json.dumps(base_doc or base)}
        for name, text in files.items():
            (tmp / name).write_text(text, encoding="utf-8")
        cmd = [sys.executable, str(root / "tools" / "memgate.py"), "--root", str(root), "--corpus", "full", "--only", B5, B6,
               "--caps", str(tmp / "caps.json"), "--baseline", str(tmp / "base.json"), "--build-log", str(tmp / "b5.log")]
        cmd += list(args) or ["--build-log-low-memory", str(tmp / "b6.log")]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    b5_base = base["workloads"][B5]["rss_mb"]
    rc, out = gate(b5_base, b6_base)
    expect(rc == 0 and "MEMGATE PASS" in out and "| %s |" % B6 in out and "WARN" not in out, "baseline values: " + out)
    expect("information only" in out and "1.60 x" in out, "wall ratio line missing: " + out)
    rc, out = gate(b5_base, b6_base, b6_wall=5000.0)
    expect(rc == 0 and "10.00 x" in out, "a slow B6 must not fail: " + out)

    low_cap = copy.deepcopy(caps)
    low_cap["milestones"]["M2"][B6]["rss_mb"] = 200
    for plat in low_cap.get("platforms", {}).values():   # platform caps override shared (T651r)
        if B6 in plat.get("milestones", {}).get("M2", {}):
            plat["milestones"]["M2"][B6]["rss_mb"] = 200
    rc, out = gate(b5_base, b6_base, caps_doc=low_cap)
    expect(rc == 1 and "%s: rss_mb %.1f above the active milestone cap 200.0" % (B6, b6_base) in out, "200 MB cap: " + out)

    lowered = copy.deepcopy(base)
    lowered["workloads"][B6]["rss_mb"] = round(b6_base * 0.8, 1)
    for plat in lowered.get("platforms", {}).values():   # seed the platform entry the ratchet reads
        plat.setdefault("workloads", {})[B6] = {"rss_mb": round(b6_base * 0.8, 1)}
    rc, out = gate(b5_base, b6_base, base_doc=lowered)
    expect(rc == 1 and "MEMGATE FAIL %s: rss_mb" % B6 in out and "x 1.15" in out, "baseline -20 %: " + out)

    rc, out = gate(980.0, b6_base)
    expect(rc == 0 and "- WARN %s: rss_mb 980.0 above the early-warning level 970.0" % B5 in out, "B5 980 MB: " + out)
    rc, out = gate(970.0, b6_base)
    expect(rc == 0 and "WARN" not in out, "B5 970 MB is not above the warn level: " + out)

    rc, out = gate(b5_base, 0.0)                                   # a reused stage reports a zero peak
    expect(rc == 1 and "%s: measurement failed" % B6 in out, "zero peak must fail: " + out)
    rc, out = gate(0.0, b6_base)
    expect(rc == 1 and "%s: measurement failed" % B5 in out, "zero B5 peak must fail: " + out)
    fake_compiler = tmp / "no_bundle" / "axiomc2.exe"
    fake_compiler.parent.mkdir(exist_ok=True)
    fake_compiler.write_bytes(b"")
    rc, out = gate(b5_base, b6_base, args=("--compiler", str(fake_compiler)))
    expect(rc == 1 and "no axiomc bundle" in out and "MEMGATE FAIL" in out, "missing bundle must fail: " + out)
    print("b6-gate checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
