#!/usr/bin/env python3
"""memgate - compiler memory baseline and ratchet (T781; ADR-0064 D6, SPEC-76 AXS-MEM-003, REQ-OWNER-012).

    python tools/memgate.py --corpus small|full [--compiler PATH] [--build-log LOG ...] [--root DIR]
                            [--build-log-low-memory LOG ...] [--bundle FILE]
                            [--baseline FILE] [--caps FILE] [--milestone M0|M1|M2] [--runs N]
                            [--update-baseline [--allow-raise ADR-NNNN]] [--json-out FILE] [--only ID ...]

Corpus (`tests/perf/memory/corpus.json`): B1 hello (-O0, -O1), B2 `examples/json_fmt` -O1, B3
`tests/run/numeric/intrinsic_ops.ax` -O1, B4 `tools/gen_large.py --lines 10000 --seed 1` -O1 (generated into a
temporary directory, never committed) are compiled one at a time with `build -O<n> --mem-report` and read from the
`mem: total` line (`arenas=` deterministic bytes, `heap_peak=` once T779 prints it, `peak_rss=` MB). B5 (corpus
`full`) is parsed from the `SEED-A/STAGE1/STAGE2/STAGE3 ... peak_ws=..MB, peak_commit=..MB` lines of a
`tools/build_axiomc.py` / `tools/bootstrap.py` log (`--build-log`, repeatable).

B6 (corpus `full`; T793, ADR-0064 D2/D5) is the peak of the axiomc self-build with `--low-memory` (parent and per-unit
children together). It is measured by compiling the axiomc bundle once: `--bundle`, else the `axiomc_bundle.ax` that
the fixed-point build left in `dir_stage3_O1/` (or `dir_stage2_O1/`) next to the compiler. A log of a
`build_axiomc.py --low-memory` run may replace the compile (`--build-log-low-memory`; the OK lines do not say that the
flag was on, so such a log is named explicitly and is never read for B5). A B6 that cannot be measured is a FAIL. The
ratio of its wall time to the default self-build (`wall=` of the `--build-log`) is printed as information only.

`warn` in caps.json names early-warning levels (B5: 970 MB of the 1024 MB cap): a WARN line, never a verdict.
Stages a log reports with a zero peak (reused from a cache, nothing was compiled) are not measurements.

A workload FAILS when a deterministic number (`arenas_bytes`, `heap_peak_bytes`) exceeds baseline x 1.02, its RSS
exceeds baseline x 1.15, a number exceeds the cap of the active milestone (`tests/perf/memory/caps.json`), the
baseline has no entry for it, or the compile failed / printed no `mem: total` line / its deterministic numbers
differ between the `--runs` repetitions by more than 0.1 % (smaller differences, observed ~13 bytes of 47 MB, are absorbed by taking the
maximum of the runs). Exit 0 = all pass, 1 = some workload fails, 2 = usage/environment error.

Platform dimension (T651r): the shared `workloads` of baseline.json and the shared caps are the Windows x64
reference of ADR-0064 D2. A non-Windows host records its own numbers under `platforms.<platform>.workloads`
(first recording is not a raise of the Windows numbers; afterwards the same ratchet applies inside the platform
section) and may override caps under `platforms.<platform>` in caps.json. The RSS metric itself is per platform:
on Windows it is `max(ws_peak, commit_peak)` (ADR-0064 D1, commit is a real charge there); on Linux
`commit_peak` is VmPeak, the peak *virtual* size, which counts the 64 MB stack reserve that is never resident,
so Linux RSS is `ws_peak` (VmHWM, the true peak resident set). The milestone caps are the same numbers on both
platforms; nothing is weakened to make Linux pass (REQ-OWNER-012).

`--update-baseline` only LOWERS numbers (deterministic: any decrease; RSS: a decrease of more than 5 %, so noise
does not ratchet the baseline to the luckiest run) and records numbers that have no baseline yet. Raising a number
needs `--allow-raise ADR-NNNN` naming an existing `spec/decisions/ADR-NNNN-*.md`; every raise is logged in the
baseline's `raised` list. The comparison runs afterwards against the updated baseline (the exit status).

Test hook (no compiler involved): `--fake` (or `MEMGATE_FAKE=1`) replaces the measurements by the baseline numbers
scaled by `MEMGATE_FAKE_DET_PCT` (deterministic keys) and `MEMGATE_FAKE_RSS_PCT` (RSS), percentages, default 0.
Python 3 standard library only.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostenv  # noqa: E402
ROOT_DEFAULT = HERE.parent

DET_KEYS = ("arenas_bytes", "heap_peak_bytes")      # deterministic: tolerance 2 %
RSS_KEY = "rss_mb"                                  # OS number: tolerance 15 %
DET_TOL = 1.02
RSS_TOL = 1.15
DET_RUN_TOL = 0.001                                 # deterministic numbers of repeated runs may differ by 0.1 %
RSS_LOWER_FACTOR = 0.95                             # --update-baseline lowers RSS only below baseline x 0.95
MEM_DIR = "tests/perf/memory"
ADR_RE = re.compile(r"^ADR-(\d{4})$")

TOTAL_RE = re.compile(r"^mem: total (?P<rest>.*)$", re.M)
LOG_RE = re.compile(r"^(?P<stage>SEED-A|STAGE[123])(?: \((?P<opt>O\d)\))? OK:.*?"
                    r"peak_ws=(?P<ws>[\d.]+)MB, peak_commit=(?P<commit>[\d.]+)MB", re.M)
WALL_RE = re.compile(r"\bwall=([\d.]+)s")
LOW_MEM_KIND = "selfbuild_low_memory"
BUNDLE_DIRS = ("dir_stage3_O1", "dir_stage2_O1")     # where build_axiomc.py leaves the axiomc bundle, newest first


class MemgateError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------------------------------------------

def platform_key():
    """The baseline/caps platform of this host: `windows-x86_64`, `linux-x86_64`, else `<sys.platform>-<machine>`."""
    if hostenv.WINDOWS:
        return "windows-x86_64"
    if sys.platform.startswith("linux"):
        return "linux-x86_64"
    return "%s-%s" % (sys.platform, (platform.machine() or "unknown").lower())


def parse_mem_total(text, plat=None):
    """The numbers of the `mem: total ...` line of a `--mem-report` output, or None when there is no such line.
    Keys: arenas_bytes, rss_mb, ws_mb, commit_mb and, when the compiler prints them (T779), heap_peak_bytes /
    heap_live_bytes. `rss_mb` is the platform metric (T651r): Linux `ws_peak` (VmHWM; `commit_peak` there is
    VmPeak virtual size incl. the never-resident 64 MB stack reserve), elsewhere the printed `peak_rss`, else
    `max(ws_peak, commit_peak)`."""
    plat = plat or platform_key()
    m = None
    for m in TOTAL_RE.finditer(text):
        pass
    if m is None:
        return None
    fields = dict(re.findall(r"(\w+)=([\d.]+)", m.group("rest")))
    if "arenas" not in fields:
        return None
    out = {"arenas_bytes": int(fields["arenas"])}
    if plat.startswith("linux") and "ws_peak" in fields:
        out["rss_mb"] = float(fields["ws_peak"])
    elif "peak_rss" in fields:
        out["rss_mb"] = float(fields["peak_rss"])
    elif "ws_peak" in fields and "commit_peak" in fields:
        out["rss_mb"] = max(float(fields["ws_peak"]), float(fields["commit_peak"]))
    if "ws_peak" in fields:
        out["ws_mb"] = float(fields["ws_peak"])
    if "commit_peak" in fields:
        out["commit_mb"] = float(fields["commit_peak"])
    if "heap_peak" in fields:
        out["heap_peak_bytes"] = int(float(fields["heap_peak"]))
    if "heap_live" in fields:
        out["heap_live_bytes"] = int(float(fields["heap_live"]))
    return out


def parse_build_log(text):
    """Every `SEED-A|STAGE1|STAGE2|STAGE3 (<opt>) OK: ... peak_ws=<MB>, peak_commit=<MB>` line of a build log as
    {stage, opt, ws_mb, commit_mb, rss_mb} (rss = max(ws, commit), the ADR-0064 D1 metric), in log order."""
    out = []
    for m in LOG_RE.finditer(text):
        ws, cm = float(m.group("ws")), float(m.group("commit"))
        rec = {"stage": m.group("stage"), "opt": m.group("opt"), "ws_mb": ws, "commit_mb": cm, "rss_mb": max(ws, cm)}
        wall = WALL_RE.search(m.group(0))
        if wall:
            rec["wall_s"] = float(wall.group(1))
        out.append(rec)
    return out


def b5_measurement(records, wl):
    """Numbers of the buildlog workload `wl` from parsed log records: the maximum RSS over the stages the workload
    names (and its opt level), or None when the log has none of them."""
    sel = log_stages(records, wl)
    if not sel:
        return None
    best = max(sel, key=lambda r: r["rss_mb"])
    out = {"rss_mb": round(best["rss_mb"], 1), "ws_mb": best["ws_mb"], "commit_mb": best["commit_mb"],
           "source": "%s%s" % (best["stage"], (" (%s)" % best["opt"]) if best["opt"] else "")}
    if "wall_s" in best:
        out["wall_s"] = best["wall_s"]
    return out


def log_stages(records, wl):
    """The records of the stages (and opt level) `wl` names that really compiled something (peak > 0)."""
    return [r for r in records if r["stage"] in wl["stages"] and r["rss_mb"] > 0
            and (wl.get("log_opt") is None or r["opt"] == wl["log_opt"])]


def find_bundle(compiler, explicit=None):
    """The axiomc bundle B6 compiles: `explicit`, else the one of the fixed-point build next to the compiler."""
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    for d in BUNDLE_DIRS:
        p = Path(compiler).parent / d / "axiomc_bundle.ax"
        if p.is_file():
            return p
    return None


def measure_selfbuild(compiler, bundle, root, tmp, low_memory, label="memgate_selfbuild_O1"):
    """One -O1 self-build of `bundle` by `compiler` (also used by tests/perf/memory/certify.py). The peak is taken by
    tools/bootstrap.py (with `low_memory`: the Win32 job object, parent and children together), which also keeps heavy
    stages from running concurrently (AXS-MEM-009). Returns the numbers, or {"error": text}."""
    sys.path.insert(0, str(HERE))
    import bootstrap  # noqa: WPS433
    d = Path(tmp) / ("self_lm" if low_memory else "self")
    d.mkdir(parents=True, exist_ok=True)
    local = d / "axiomc_bundle.ax"
    local.write_bytes(Path(bundle).read_bytes())
    try:
        r = bootstrap.run_stage_build(label, str(Path(compiler).resolve()), str(local), str(d / hostenv.exe_name("axiomc3")),
                                      str(Path(root) / "std"), bootstrap.DEFAULT_STACK_RESERVE, "O1", False, str(d),
                                      bootstrap.clean_bootstrap_env(), low_memory=low_memory)
    except OSError as e:
        return {"error": "cannot run the self-build: %s" % e}
    if r["rc"] != 0:
        return {"error": "self-build exited %d: %s" % (r["rc"], (r["stderr"] or r["stdout"])[-600:].strip())}
    if r["peak_mb"] <= 0:
        return {"error": "the host reported no peak memory for the self-build"}
    return {"rss_mb": round(r["peak_mb"], 1), "ws_mb": round(r["peak_ws_mb"], 1), "commit_mb": round(r["peak_commit_mb"], 1),
            "wall_s": round(r["wall_s"], 2), "sha256": r["sha256"][:16]}


def b6_wall_note(rows_measured, records, workloads):
    """Information line: B6 wall time / median wall time of the default self-build stages of the build log."""
    for wl in workloads:
        m = rows_measured.get(wl["id"], {})
        if wl["kind"] != LOW_MEM_KIND or "wall_s" not in m:
            continue
        walls = sorted(r["wall_s"] for r in log_stages(records, wl) if r.get("wall_s", 0) > 0)
        if not walls:
            return ["- info %s: wall %.1f s; no default self-build wall time in the build log to compare with" % (wl["id"], m["wall_s"])]
        mid = (walls[(len(walls) - 1) // 2] + walls[len(walls) // 2]) / 2.0
        return ["- info %s: wall %.1f s / default self-build %.1f s = %.2f x (information only, never a verdict)"
                % (wl["id"], m["wall_s"], mid, m["wall_s"] / mid)]
    return []


def warnings_of(measured, warn_map):
    """WARN lines for numbers above the early-warning level of caps.json `warn` (no effect on the verdict)."""
    out = []
    for wid, lim in sorted(warn_map.items()):
        m = measured.get(wid, {})
        for k, level in sorted(lim.items()):
            if k in m and m[k] > level:
                out.append("- WARN %s: %s %.1f above the early-warning level %.1f" % (wid, k, m[k], level))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Corpus, baseline, caps
# ---------------------------------------------------------------------------------------------------------------

def read_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise MemgateError("cannot read %s %s: %s" % (what, path, e))
    except ValueError as e:
        raise MemgateError("%s %s is not valid JSON: %s" % (what, path, e))


def select_workloads(corpus, tier, only=None):
    wls = [w for w in corpus["workloads"] if tier == "full" or w["tier"] == "small"]
    if only:
        unknown = sorted(set(only) - {w["id"] for w in corpus["workloads"]})
        if unknown:
            raise MemgateError("unknown workload id(s): %s" % " ".join(unknown))
        wls = [w for w in corpus["workloads"] if w["id"] in only]
    return wls


def baseline_workloads(base, plat=None):
    """The workload numbers a run on `plat` compares against: the shared (Windows reference) `workloads` with the
    platform section `platforms.<plat>.workloads` overriding key by key (T651r)."""
    plat = plat or platform_key()
    out = {wid: dict(vals) for wid, vals in base.get("workloads", {}).items()}
    for wid, vals in base.get("platforms", {}).get(plat, {}).get("workloads", {}).items():
        out.setdefault(wid, {}).update(vals)
    return out


def active_caps(caps, milestone, plat=None):
    """{workload id: {key: limit}} of the milestone (`always` caps first, the milestone's override them, then the
    platform section `platforms.<plat>` of caps.json overrides both, T651r)."""
    plat = plat or platform_key()
    ms = milestone or caps.get("active") or "M0"
    if ms not in caps.get("milestones", {}):
        raise MemgateError("milestone %s is not defined in caps.json (%s)" % (ms, ", ".join(sorted(caps.get("milestones", {})))))
    pcaps = caps.get("platforms", {}).get(plat, {})
    out = {}
    for src in (caps.get("always", {}), caps["milestones"][ms],
                pcaps.get("always", {}), pcaps.get("milestones", {}).get(ms, {})):
        for wid, lim in src.items():
            out.setdefault(wid, {}).update(lim)
    return ms, out


def compare(measured, baseline, cap_map):
    """One row per workload: {id, status PASS|FAIL, problems[], notes[], measured, baseline, limits}. `measured` maps
    id -> numbers dict or {"error": text}; `baseline` is the `workloads` object of baseline.json."""
    rows = []
    for wid in sorted(measured):
        m = measured[wid]
        row = {"id": wid, "status": "PASS", "problems": [], "notes": [], "measured": m, "baseline": baseline.get(wid)}
        rows.append(row)
        if "error" in m:
            row["problems"].append("measurement failed: %s" % m["error"])
            row["status"] = "FAIL"
            continue
        b = baseline.get(wid)
        if b is None:
            row["problems"].append("no baseline entry (run `python tools/memgate.py --corpus <tier> --update-baseline`)")
        else:
            for k in DET_KEYS:
                if k not in m:
                    continue
                if k not in b:
                    row["notes"].append("%s has no baseline yet (not compared)" % k)
                elif m[k] * 100 > b[k] * int(round(DET_TOL * 100)):
                    row["problems"].append("%s %d > baseline %d x %.2f (+%.2f %%)" % (k, m[k], b[k], DET_TOL, pct(m[k], b[k])))
            if RSS_KEY in m and RSS_KEY in b and m[RSS_KEY] > b[RSS_KEY] * RSS_TOL + 1e-9:
                row["problems"].append("rss_mb %.1f > baseline %.1f x %.2f (+%.1f %%)" % (m[RSS_KEY], b[RSS_KEY], RSS_TOL, pct(m[RSS_KEY], b[RSS_KEY])))
            elif RSS_KEY in m and RSS_KEY not in b:
                row["notes"].append("rss_mb has no baseline yet (not compared)")
        lim = cap_map.get(wid, {})
        row["limits"] = lim
        for k, cap in sorted(lim.items()):
            if k in m and m[k] > cap:
                row["problems"].append("%s %.1f above the active milestone cap %.1f" % (k, m[k], cap))
        if row["problems"]:
            row["status"] = "FAIL"
    return rows


def pct(a, b):
    return 0.0 if not b else (a - b) * 100.0 / b


def update_baseline(base, measured, allow_raise, adr_exists=None, plat=None):
    """Return (new baseline dict, changes[]). Lowers deterministic numbers, lowers RSS only below baseline x 0.95,
    records numbers without baseline; a number that grew stays (raised only with `allow_raise` = an ADR id).
    With `plat` naming a non-Windows platform (T651r) the numbers go to `platforms.<plat>.workloads`: a key the
    platform section does not have yet is recorded from the real run even when it is above the shared Windows
    number (that is a first recording, not a raise); afterwards the ratchet compares inside the section.
    `plat=None` keeps the shared Windows section (the pre-T651r behaviour); `run` passes the host platform."""
    plat = plat or "windows-x86_64"
    new = json.loads(json.dumps(base))
    new.setdefault("schema", 1)
    if plat == "windows-x86_64":
        wls = new.setdefault("workloads", {})
        section = None
    else:
        section = new.setdefault("platforms", {}).setdefault(plat, {})
        wls = section.setdefault("workloads", {})
    changes = []
    if allow_raise is not None:
        if not ADR_RE.match(allow_raise):
            raise MemgateError("--allow-raise needs an ADR id like ADR-0064, got %r" % allow_raise)
        if adr_exists is not None and not adr_exists(allow_raise):
            raise MemgateError("--allow-raise %s: no spec/decisions/%s-*.md exists" % (allow_raise, allow_raise))
    for wid in sorted(measured):
        m = measured[wid]
        if "error" in m:
            continue
        e = wls.setdefault(wid, {})
        for k in DET_KEYS + (RSS_KEY,):
            if k not in m:
                continue
            old = e.get(k)
            if old is None:
                e[k] = m[k]
                changes.append((wid, k, None, m[k], "recorded" if section is None else "recorded (%s)" % plat))
            elif (k == RSS_KEY and m[k] < old * RSS_LOWER_FACTOR) or (k != RSS_KEY and m[k] < old):
                e[k] = m[k]
                changes.append((wid, k, old, m[k], "lowered"))
            elif m[k] > old and allow_raise is not None:
                e[k] = m[k]
                rec = {"workload": wid, "key": k, "from": old, "to": m[k],
                       "adr": allow_raise, "date": datetime.date.today().isoformat()}
                if section is not None:
                    rec["platform"] = plat
                new.setdefault("raised", []).append(rec)
                changes.append((wid, k, old, m[k], "RAISED (%s)" % allow_raise))
    return new, changes


# ---------------------------------------------------------------------------------------------------------------
# Measuring
# ---------------------------------------------------------------------------------------------------------------

def run_compiler(compiler, src, opt, out_exe, cwd, timeout, launcher=None):
    cmd = ([launcher] if launcher else []) + [str(compiler), "build", "-%s" % opt, "--mem-report", "-o", str(out_exe), str(src)]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": "timeout after %ds: %s" % (timeout, " ".join(cmd))}
    except OSError as e:
        raise MemgateError("cannot run the compiler %s: %s" % (compiler, e))
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode != 0:
        return {"error": "`%s` exited %d: %s" % (" ".join(cmd), p.returncode, (p.stderr.decode("utf-8", "replace") or out)[-300:].strip())}
    nums = parse_mem_total(out)
    if nums is None:
        return {"error": "no `mem: total` line in the output of `%s` (compiler without --mem-report?)" % " ".join(cmd)}
    nums["wall_s"] = round(time.time() - t0, 2)
    return nums


def measure_compile(compiler, wl, root, tmp, runs, timeout, launcher=None):
    """Compile one workload `runs` times: deterministic numbers must be identical, RSS is the minimum."""
    if "gen" in wl:
        g = wl["gen"]
        src = Path(tmp) / ("%s.ax" % wl["id"])
        r = subprocess.run([sys.executable, str(root / g["tool"]), "--lines", str(g["lines"]), "--seed", str(g["seed"]),
                            "-o", str(src)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            return {"error": "generator failed: %s" % r.stderr.decode("utf-8", "replace")[-200:]}
    else:
        src = root / wl["src"]
        if not src.is_file():
            return {"error": "source %s does not exist" % wl["src"]}
    results = []
    for i in range(runs):
        exe = Path(tmp) / hostenv.exe_name("%s.%d" % (wl["id"], i))
        r = run_compiler(compiler, src, wl["opt"], exe, root, timeout, launcher)
        try:
            exe.unlink()
        except OSError:
            pass
        if "error" in r:
            return r
        results.append(r)
    out = dict(results[0])
    for k in DET_KEYS:
        vals = [r[k] for r in results if k in r]
        if not vals:
            continue
        if len(vals) != len(results) or (max(vals) - min(vals)) * 1000 > max(vals):
            return {"error": "NONDETERMINISTIC %s: %s between %d runs (more than %.1f %% apart)" % (
                k, "/".join(str(r.get(k)) for r in results), len(results), DET_RUN_TOL * 100)}
        out[k] = max(vals)           # the runs differ by a few bytes at most (observed: ~13 bytes of 47 MB); keep the worst
    out["rss_mb"] = min(r["rss_mb"] for r in results if "rss_mb" in r) if all("rss_mb" in r for r in results) else None
    if out["rss_mb"] is None:
        del out["rss_mb"]
    out["runs"] = runs
    return out


def measure_fake(wl, baseline, det_pct, rss_pct):
    b = baseline.get(wl["id"])
    if b is None:
        return {"error": "fake mode: no baseline entry"}
    out = {}
    for k in DET_KEYS:
        if k in b:
            out[k] = int(round(b[k] * (1 + det_pct / 100.0)))
    if RSS_KEY in b:
        out[RSS_KEY] = round(b[RSS_KEY] * (1 + rss_pct / 100.0), 1)
    return out


def sha256_prefix(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def machine_info():
    ram = None
    try:
        sys.path.insert(0, str(HERE))
        import axtest  # noqa: WPS433
        ram = axtest.available_ram_bytes()
    except Exception:
        ram = None
    return {"os": platform.platform(), "cpus": os.cpu_count() or 0,
            "free_ram_mb_at_run": None if ram is None else int(ram / (1 << 20))}


# ---------------------------------------------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------------------------------------------

def fmt_cell(m, b, key, scale=1.0, fmt="%.1f"):
    if key not in m:
        return "-"
    cur = fmt % (m[key] / scale)
    if b and key in b:
        return "%s (%+.1f %%)" % (cur, pct(m[key], b[key]))
    return cur


def table(rows):
    L = ["| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |",
         "|---|---|---|---|---|---|"]
    for r in rows:
        m, b = r["measured"], r.get("baseline") or {}
        if "error" in m:
            L.append("| %s | - | - | - | - | FAIL |" % r["id"])
            continue
        cap = ", ".join("%s<=%g" % (k, v) for k, v in sorted(r.get("limits", {}).items())) or "-"
        L.append("| %s | %s | %s | %s | %s | %s |" % (
            r["id"], fmt_cell(m, b, "arenas_bytes", 1048576.0, "%.2f"), fmt_cell(m, b, "heap_peak_bytes", 1048576.0, "%.2f"),
            fmt_cell(m, b, RSS_KEY), cap, r["status"]))
    return "\n".join(L)


def report(rows, milestone, corpus_tier, extra_lines=(), plat=None):
    L = ["### memgate (`tools/memgate.py`, corpus %s, milestone %s, platform %s)" % (
        corpus_tier, milestone, plat or platform_key()), "", table(rows), ""]
    for r in rows:
        for p in r["problems"]:
            L.append("- MEMGATE FAIL %s: %s" % (r["id"], p))
        for n in r["notes"]:
            L.append("- note %s: %s" % (r["id"], n))
    L.extend(extra_lines)
    bad = [r["id"] for r in rows if r["status"] == "FAIL"]
    L.append("MEMGATE %s (%d workload(s)%s)" % ("FAIL" if bad else "PASS", len(rows), (": " + " ".join(bad)) if bad else ""))
    return "\n".join(L)


# ---------------------------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------------------------

def build_parser():
    ap = argparse.ArgumentParser(prog="memgate.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--corpus", choices=("small", "full"), required=True)
    ap.add_argument("--compiler", default=None, help="compiler under test (default <root>/build/axiomc2[.exe])")
    ap.add_argument("--root", default=str(ROOT_DEFAULT))
    ap.add_argument("--baseline", default=None, help="default <root>/%s/baseline.json" % MEM_DIR)
    ap.add_argument("--caps", default=None, help="default <root>/%s/caps.json" % MEM_DIR)
    ap.add_argument("--milestone", default=None, help="override the `active` milestone of caps.json")
    ap.add_argument("--build-log", action="append", default=[], metavar="LOG", help="build_axiomc.py/bootstrap.py output (B5)")
    ap.add_argument("--build-log-low-memory", action="append", default=[], metavar="LOG",
                    help="output of a `build_axiomc.py --low-memory` run: B6 is read from it instead of compiled")
    ap.add_argument("--bundle", default=None, help="axiomc bundle B6 compiles (default: the one next to the compiler)")
    ap.add_argument("--runs", type=int, default=2, help="compiles per workload (default 2: determinism + min RSS)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per compile")
    ap.add_argument("--only", nargs="*", default=None, metavar="ID", help="restrict to these workload ids")
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--allow-raise", default=None, metavar="ADR-NNNN")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--launcher", default=None, help=argparse.SUPPRESS)   # self-test hook: run `<launcher> <compiler> ...`
    ap.add_argument("--platform", default=None, metavar="KEY",
                    help="baseline/caps platform section (default: this host, e.g. linux-x86_64)")
    ap.add_argument("--fake", action="store_true", help="test hook: measurements = scaled baseline (see --help text)")
    return ap


def run(opts):
    root = Path(opts.root).resolve()
    mem_dir = root / MEM_DIR
    corpus = read_json(mem_dir / "corpus.json", "corpus")
    caps = read_json(opts.caps or mem_dir / "caps.json", "caps")
    bpath = Path(opts.baseline) if opts.baseline else mem_dir / "baseline.json"
    if bpath.is_file():
        base = read_json(bpath, "baseline")
    elif opts.update_baseline:
        base = {"schema": 1, "workloads": {}}
    else:
        raise MemgateError("baseline %s does not exist (record it with --update-baseline)" % bpath)
    wls = select_workloads(corpus, opts.corpus, opts.only)
    plat = getattr(opts, "platform", None) or platform_key()
    ms, cap_map = active_caps(caps, opts.milestone, plat)
    fake = opts.fake or os.environ.get("MEMGATE_FAKE") == "1"
    compiler = None
    records = []
    lm_records = []
    if fake:
        det = float(os.environ.get("MEMGATE_FAKE_DET_PCT", "0"))
        rss = float(os.environ.get("MEMGATE_FAKE_RSS_PCT", "0"))
    else:
        needs_compile = any(w["kind"] == "compile" or (w["kind"] == LOW_MEM_KIND and not opts.build_log_low_memory)
                            for w in wls)
        needs_log = any(w["kind"] == "buildlog" for w in wls)
        if needs_compile:
            compiler = Path(opts.compiler) if opts.compiler else root / hostenv.default_compiler_arg()
            if not compiler.is_absolute():
                compiler = Path.cwd() / compiler
            if not compiler.is_file():
                raise MemgateError("compiler %s does not exist" % compiler)
        if needs_log:
            if not opts.build_log:
                raise MemgateError("corpus %s measures B5: pass the build log(s) with --build-log" % opts.corpus)
        for paths, into in ((opts.build_log, records), (opts.build_log_low_memory, lm_records)):
            for lp in paths:
                try:
                    into += parse_build_log(Path(lp).read_bytes().decode("utf-8", "replace"))
                except OSError as e:
                    raise MemgateError("cannot read build log %s: %s" % (lp, e))
    measured = {}
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="memgate-") as tmp:
        for wl in wls:
            if fake:
                m = measure_fake(wl, baseline_workloads(base, plat), det, rss)
            elif wl["kind"] == "compile":
                m = measure_compile(compiler, wl, root, tmp, max(1, opts.runs), opts.timeout, opts.launcher)
            elif wl["kind"] == LOW_MEM_KIND and opts.build_log_low_memory:
                m = b5_measurement(lm_records, wl)
                if m is None:
                    m = {"error": "no %s line for %s with a peak in the --low-memory build log(s)" % (
                        "/".join(wl["stages"]), wl.get("log_opt"))}
            elif wl["kind"] == LOW_MEM_KIND:
                bundle = find_bundle(compiler, opts.bundle)
                if bundle is None:
                    m = {"error": "no axiomc bundle: %s (run tools/build_axiomc.py --stage 3, or pass --bundle)"
                         % (opts.bundle or " or ".join(str(compiler.parent / d / "axiomc_bundle.ax") for d in BUNDLE_DIRS))}
                else:
                    m = measure_selfbuild(compiler, bundle, root, tmp, True)
            else:
                m = b5_measurement(records, wl)
                if m is None:
                    m = {"error": "no %s line%s in the build log(s)" % ("/".join(wl["stages"]),
                                                                       (" for %s" % wl["log_opt"]) if wl.get("log_opt") else "")}
            measured[wl["id"]] = m
            print("memgate: %s %s" % (wl["id"], json.dumps(m, sort_keys=True)), file=sys.stderr, flush=True)
    extra = []
    changes = []
    if opts.update_baseline:
        if fake:
            raise MemgateError("--update-baseline cannot be combined with --fake")

        def adr_exists(adr):
            return any((root / "spec" / "decisions").glob("%s-*.md" % adr))

        base, changes = update_baseline(base, measured, opts.allow_raise, adr_exists, plat)
        if changes:
            rec = {"date": datetime.date.today().isoformat(), "machine": machine_info(),
                   "compiler": compiler.name if compiler else None,
                   "compiler_sha256": sha256_prefix(compiler) if compiler else None,
                   "build_logs": [Path(p).name for p in opts.build_log + opts.build_log_low_memory]}
            if plat == "windows-x86_64":
                base["recorded"] = rec
            else:
                base.setdefault("platforms", {}).setdefault(plat, {})["recorded"] = rec
            bpath.parent.mkdir(parents=True, exist_ok=True)
            bpath.write_text(json.dumps(base, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        extra.append("baseline %s: %s" % (bpath, ("%d change(s)" % len(changes)) if changes else "unchanged (nothing lowered or recorded)"))
        for wid, k, old, new, what in changes:
            extra.append("- baseline %s %s.%s: %s -> %s" % (what, wid, k, "(none)" if old is None else old, new))
    extra += warnings_of(measured, caps.get("warn", {}))
    extra += b6_wall_note(measured, records, wls)
    rows = compare(measured, baseline_workloads(base, plat), cap_map)
    md = report(rows, ms, opts.corpus, extra, plat)
    result = {"schema": 1, "tool": "memgate", "corpus": opts.corpus, "milestone": ms, "platform": plat,
              "baseline": str(bpath), "fake": fake,
              "compiler": str(compiler) if compiler else None, "wall_s": round(time.time() - t0, 1),
              "machine": machine_info(), "rows": rows, "changes": [list(c) for c in changes],
              "exit": 1 if any(r["status"] == "FAIL" for r in rows) else 0, "markdown": md}
    return result


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass
    opts = build_parser().parse_args(argv)
    try:
        result = run(opts)
    except MemgateError as e:
        print("memgate: %s" % e, file=sys.stderr)
        return 2
    print(result["markdown"])
    if opts.json_out:
        Path(opts.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(opts.json_out).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main())
