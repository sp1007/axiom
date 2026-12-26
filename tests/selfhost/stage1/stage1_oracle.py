#!/usr/bin/env python3
"""Stage-1 equivalence oracle (T086 / T436; INV-BOOT-002, SPEC-00 §6, SPEC-20 §4/§6/§7).

Usage: stage1_oracle.py <compiler> <tmp> <root> [--full]

Since T794 the `axiomc1.exe` of a normal build comes from the REDUCED stage-1 bundle (tools/bootstrap.py): it can
build the compiler, but functions a compiler build never executes are stubs (exit 97). The default run therefore
uses that axiomc1 only for `build`, and `{compiler}` (`axiomc2`) for everything else; `--full` (run by
tests/build/stage1_bundle/full_stage1_parity.test in the periodic sweeps, about 4.3 GB) rebuilds the complete
axiomc1 and verifies on it what is marked [full] below. `--full` is implied when there is no `axiomc2`.

Verifies:
1. `tools/bootstrap.py` validates the pre-built `axiomc1.exe` of the build against its input manifest (or builds it
   from `axiom0.exe`) using the 64 MB stack reserve (ADR-0003), `--std-root <std>`, and host toolchains (`gcc`,
   `ld`, `as`) stripped from `PATH`. [full]: the complete axiomc1.
2. `{compiler}` [full: `axiomc1`] produces canonical-identical `--json` diagnostics (`check --json`) to `axiom0`
   across clean and error programs spanning lex, parse, resolve, hir, typeck, own, borrow, mono, mir, and driver.
3. `{compiler}` and `axiom0` both compile representative `tests/run` programs (`-O0` and `-O1`) with identical
   exit codes and runtime execution outputs, and `axiomc1` produces byte-identical `--emit=obj` and `.exe`
   artifacts to `{compiler}`. A build on which the reduced axiomc1 reaches a stub is listed and not compared,
   except the `.exe` builds (`-O0`, `-O1`) of the stage-0 smoke set (`bootstrap.STAGE0_SMOKE_SET`, added to the
   sample here): the stub list is recorded over them, so every one must be compared. [full]: every build.
4. `tools/axtest.py` passes with `--exclude-requires axiom0-internal --no-cache -j 2` and `0 WEAK-NATIVE` on
   `{compiler}` multi-kind test slices [full: one slice on `axiomc1`, one on `{compiler}`].

Any failure prints the failing step identifier and a detailed diff/diagnostic to both `stderr` and
`stdout` before exiting non-zero.
"""

import concurrent.futures
import difflib
import glob
import json
import os
import shutil
import subprocess
import sys


UI_DIAG_PATTERNS = [
    "tests/ui/lex/*.ax",
    "tests/ui/parse/*.ax",
    "tests/ui/resolve/*.ax",
    "tests/ui/hir/*.ax",
    "tests/ui/typeck/*.ax",
    "tests/ui/own/*.ax",
    "tests/ui/borrow/*.ax",
    "tests/ui/mono/*.ax",
    "tests/ui/mir/*.ax",
    "tests/ui/driver/*.ax",
]

RUN_PARITY_PATTERNS = [
    "tests/run/numeric/*.ax",
    "tests/run/drop/*.ax",
    "tests/run/mangle/*.ax",
    "tests/run/ptr/*.ax",
    "tests/conformance/*.ax",
]


def fail_step(step, message, detail=""):
    body = "FAIL [%s]: %s" % (step, message)
    if detail:
        body = body + "\n" + detail.rstrip("\n")
    print(body, file=sys.stderr, flush=True)
    print(body, file=sys.stdout, flush=True)
    return 1


def format_text_diff(label_a, text_a, label_b, text_b):
    lines = list(
        difflib.unified_diff(
            text_a.splitlines(keepends=True),
            text_b.splitlines(keepends=True),
            fromfile=label_a,
            tofile=label_b,
            n=3,
        )
    )
    return "".join(lines[:80])


def format_bytes_diff(label_a, bytes_a, label_b, bytes_b):
    min_len = min(len(bytes_a), len(bytes_b))
    first_diff = None
    for i in range(min_len):
        if bytes_a[i] != bytes_b[i]:
            first_diff = i
            break
    if first_diff is None and len(bytes_a) != len(bytes_b):
        first_diff = min_len
    msg = "%s len=%d vs %s len=%d" % (label_a, len(bytes_a), label_b, len(bytes_b))
    if first_diff is not None:
        a_slice = bytes_a[first_diff : first_diff + 16].hex()
        b_slice = bytes_b[first_diff : first_diff + 16].hex()
        msg += " (first diff at byte 0x%x: %s=%s vs %s=%s)" % (
            first_diff,
            label_a,
            a_slice,
            label_b,
            b_slice,
        )
    return msg


def timeout_scale():
    """The runner's `--timeout-scale` (T548a): `tools/axtest.py` exports it as `AXTEST_TIMEOUT_SCALE`.

    Missing, unparsable or non-positive values mean 1.0 (the oracle also runs stand-alone).
    """
    try:
        v = float(os.environ.get("AXTEST_TIMEOUT_SCALE", "1"))
    except ValueError:
        return 1.0
    return v if v > 0 else 1.0


_STEP = ["step0"]


def set_step(name):
    _STEP[0] = name


class StepTimeout(Exception):
    pass


def run_cmd(cmd, cwd, timeout=180):
    scale = timeout_scale()
    eff = timeout * scale
    try:
        res = subprocess.run(
            cmd,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=eff,
        )
    except subprocess.TimeoutExpired:
        raise StepTimeout("STAGE1 %s timed out after %g s (scale %g)" % (_STEP[0], eff, scale))
    return (
        res.returncode,
        res.stdout.replace(b"\r\n", b"\n"),
        res.stderr.replace(b"\r\n", b"\n"),
    )


def resolve_stage0(compiler_arg, root):
    cdir = os.path.dirname(os.path.abspath(compiler_arg))
    candidate = os.path.join(cdir, "axiom0.exe")
    if os.path.isfile(candidate):
        return candidate
    fallback = os.path.join(root, "build", "axiom0.exe")
    if os.path.isfile(fallback):
        return fallback
    return os.path.abspath(compiler_arg)


def resolve_prebuilt_stage1(compiler_arg, root):
    cdir = os.path.dirname(os.path.abspath(compiler_arg))
    for cand in (
        os.path.join(cdir, "axiomc1.exe"),
        os.path.join(root, "build", "axiomc1.exe"),
    ):
        if os.path.isfile(cand):
            return cand
    return None


def stage1_bundle_of(prebuilt_c1):
    """"reduced" or "full", as recorded in the input manifest beside a pre-built axiomc1; None without a manifest."""
    try:
        with open(prebuilt_c1 + ".inputs.json", "r", encoding="utf-8") as f:
            flags = json.load(f).get("flags") or {}
    except (OSError, ValueError):
        return None
    return flags.get("stage1_bundle", "full")


def reached_stub(result):
    """True when the reduced axiomc1 stopped in a stubbed function (exit 97 and the marker on stderr)."""
    return result[0] == 97 and b"stage-1 stub reached" in result[2]


def resolve_stage2(compiler_arg, root, stage0, axiomc1):
    arg_abs = os.path.abspath(compiler_arg)
    if os.path.isfile(arg_abs) and os.path.basename(arg_abs).lower() != "axiom0.exe":
        return arg_abs
    cdir = os.path.dirname(arg_abs)
    for cand in (
        os.path.join(cdir, "axiomc2.exe"),
        os.path.join(root, "build", "axiomc2.exe"),
    ):
        if os.path.isfile(cand):
            return cand
    return axiomc1


def is_helper_file(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for _ in range(10):
                line = f.readline()
                if not line:
                    break
                if line.strip().startswith("// test:") and "helper" in line:
                    return True
    except OSError:
        return True
    return False


POST_FREEZE_CODE = "AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP"


def stage0_reports_post_freeze(result):
    """True when the frozen axiom0 rejects a file as outside its bootstrap subset (T547).

    `result` is the `run_cmd` triple of `axiom0 check --json <file>`. Such a file exercises a
    feature added after the axiom0 freeze (SPEC-41 AXS-FLT-001 rule 2: floats), so axiomc is
    expected to diverge from axiom0 on it and it has no stage-0 parity to compare.
    """
    _rc, out_bytes, err_bytes = result
    raw = (err_bytes if err_bytes.strip() else out_bytes).decode("utf-8", "replace").strip()
    if not raw:
        return False
    try:
        doc = json.loads(raw)
    except ValueError:
        return False
    if not isinstance(doc, dict):
        return False
    for d in doc.get("diagnostics", []):
        if isinstance(d, dict) and d.get("code") == POST_FREEZE_CODE:
            return True
    return False


_AXTEST = None


def load_axtest(root):
    """Import `tools/axtest.py` of `root` (T548): the `test: ui` annotation parser is reused, not copied."""
    global _AXTEST
    if _AXTEST is None:
        tools = os.path.join(root, "tools")
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import axtest  # noqa: E402

        _AXTEST = axtest
    return _AXTEST


def stage0_fails_own_expectations(result, source, axtest):
    """True when axiom0's diagnostics provably do not satisfy the `//~` annotations of `source` (T548).

    `result` is the `run_cmd` triple of `axiom0 check --json <file>`, `source` the file's bytes and
    `axtest` the module from `load_axtest`. The annotations are read with `axtest.collect_annotations`
    and matched like `axtest`'s `run_ui` (severity, code, line; every expectation consumed exactly once;
    exit code 1 iff errors). Such a file lies outside what the frozen axiom0 handles correctly (a later
    compiler fix changed the expectation), so there is no stage-0 parity to compare.

    Only a definite mismatch answers True: malformed annotations or output that is not a schema-1
    diagnostics document (a crash) return False, so they reach the comparison and fail loudly there.
    """
    rc, out_bytes, err_bytes = result
    raw = err_bytes if err_bytes.strip() else out_bytes
    doc = axtest.parse_diag_json(raw)
    if doc is None:
        return False
    problems = []
    expected = axtest.collect_annotations(source, None, problems)
    if problems:
        return False
    actual = []
    for d in doc.get("diagnostics", []):
        if not isinstance(d, dict):
            return False
        prim = d.get("primary") or {}
        actual.append((d.get("severity"), d.get("code"), prim.get("line")))
    unmatched = list(expected)
    for sev, code, line in actual:
        for i, (_f, esev, ecode, eline) in enumerate(unmatched):
            if esev == sev and ecode == code and (eline is None or eline == line):
                del unmatched[i]
                break
        else:
            return True  # unexpected diagnostic
    if unmatched:
        return True  # missing diagnostic
    errors = sum(1 for a in actual if a[0] == "error")
    return rc != (1 if errors else 0)


def frozen_subset_skip_line(rel, result, source, axtest):
    """The `STAGE1-PARITY skipped-post-freeze` line for a sampled file, or None to compare it.

    Decided from axiom0's own result only (`result`: `run_cmd` triple of `axiom0 check --json`); the
    axiomc output never enters, so a real axiomc/axiom0 divergence on a file axiom0 gets right fails.
    """
    if stage0_reports_post_freeze(result):
        return "STAGE1-PARITY skipped-post-freeze: %s" % rel
    if source is not None and stage0_fails_own_expectations(result, source, axtest):
        return "STAGE1-PARITY skipped-post-freeze: %s (axiom0 fails its own expectations)" % rel
    return None


def collect_sample(root, patterns, per_pattern=3, accept=None, skipped=None, starved=None):
    """Pick up to `per_pattern` non-helper files per glob.

    `accept(rel)` (optional) filters candidates; a rejected file is appended to `skipped` and the
    next file of the same pattern is taken instead. A pattern that has at least one non-helper
    file but ends with none selected is appended to `starved`.
    """
    out = []
    seen = set()
    for pat in patterns:
        matches = [m for m in sorted(glob.glob(os.path.join(root, pat))) if not is_helper_file(m)]
        kept = 0
        for m in matches:
            if kept >= per_pattern:
                break
            rel = os.path.relpath(m, root).replace("\\", "/")
            if accept is not None and not accept(rel):
                if skipped is not None:
                    skipped.append(rel)
                continue
            kept += 1
            if rel not in seen:
                seen.add(rel)
                out.append(rel)
        if matches and kept == 0 and starved is not None:
            starved.append(pat)
    return out


def canonical_json_diag(r):
    rc_val, out_bytes, err_bytes = r
    raw = (err_bytes if err_bytes.strip() else out_bytes).decode("utf-8", "replace").strip()
    if not raw:
        return (rc_val, out_bytes, 1, 0, 0, [])
    doc = json.loads(raw)
    diags = []
    for d in doc.get("diagnostics", []):
        dc = dict(d)
        dc.pop("id", None)
        diags.append(dc)
    diags.sort(
        key=lambda d: (
            (d.get("primary") or {}).get("start", 0),
            (d.get("primary") or {}).get("end", 0),
            d.get("code", ""),
            d.get("message", ""),
        )
    )
    return (
        rc_val,
        out_bytes,
        doc.get("schema", 1),
        doc.get("errors", 0),
        doc.get("warnings", 0),
        diags,
    )


def format_canonical_diag(canon):
    rc_val, out_bytes, schema, errors, warnings, diags = canon
    return json.dumps(
        {
            "rc": rc_val,
            "stdout": out_bytes.decode("utf-8", "replace"),
            "schema": schema,
            "errors": errors,
            "warnings": warnings,
            "diagnostics": diags,
        },
        indent=2,
        sort_keys=True,
    )


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass

    full = sys.argv[4:] == ["--full"]
    if len(sys.argv) != 4 and not full:
        print("usage: stage1_oracle.py <compiler> <tmp> <root> [--full]", file=sys.stderr)
        return 2

    compiler_arg = os.path.abspath(sys.argv[1])
    tmp = os.path.abspath(sys.argv[2])
    root = os.path.abspath(sys.argv[3])
    os.makedirs(tmp, exist_ok=True)

    std = os.path.join(root, "std")
    stage0 = resolve_stage0(compiler_arg, root)
    axiomc1 = os.path.join(tmp, "axiomc1.exe")
    bootstrap_py = os.path.join(root, "tools", "bootstrap.py")

    # 1. Build or validate axiomc1 via tools/bootstrap.py
    set_step("step1")
    prebuilt_c1 = resolve_prebuilt_stage1(compiler_arg, root)
    # Without an axiomc2 the complete axiomc1 has to answer every step.
    full = full or resolve_stage2(compiler_arg, root, stage0, None) is None
    bundle = "full"
    if not full:
        bundle = (prebuilt_c1 and stage1_bundle_of(prebuilt_c1)) or "reduced"
    bootstrap_cmd = [
        sys.executable,
        bootstrap_py,
        "--root",
        root,
        "--stage0",
        stage0,
        "--out",
        axiomc1,
        "--std-root",
        std,
        "--stage1-bundle",
        bundle,
    ]
    if prebuilt_c1 is not None and os.path.getmtime(prebuilt_c1) >= os.path.getmtime(stage0):
        shutil.copy2(prebuilt_c1, axiomc1)
        if os.path.isfile(prebuilt_c1 + ".inputs.json"):
            shutil.copy2(prebuilt_c1 + ".inputs.json", axiomc1 + ".inputs.json")
        bootstrap_cmd.append("--reuse-existing")
    else:
        bootstrap_cmd.append("--time-passes")

    # The complete bundle takes axiom0 about 260 s alone and 580 s on a loaded machine (`--full`, sweeps only).
    rc, out, err = run_cmd(bootstrap_cmd, root, timeout=1800 if full else 600)
    if rc != 0 or not os.path.isfile(axiomc1):
        return fail_step(
            "step1:bootstrap",
            "tools/bootstrap.py failed (rc=%d)" % rc,
            "stdout:\n%s\nstderr:\n%s"
            % (out.decode("utf-8", "replace"), err.decode("utf-8", "replace")),
        )

    print(out.decode("utf-8", "replace"), end="", flush=True)
    stage2 = resolve_stage2(compiler_arg, root, stage0, axiomc1)
    checker, checker_label = (axiomc1, "axiomc1") if full else (stage2, "stage2")

    # 2. Verify canonical `--json` diagnostics across UI categories + clean programs
    set_step("step2")
    axtest = load_axtest(root)
    skip_reason = {}
    stage0_json_cache = {}

    def in_frozen_subset(rel):
        result = run_cmd([stage0, "check", "--json", "--std-root", std, rel], root)
        try:
            with open(os.path.join(root, rel), "rb") as f:
                source = f.read()
        except OSError:
            source = None
        reason = frozen_subset_skip_line(rel, result, source, axtest)
        if reason is not None:
            skip_reason[rel] = reason
            return False
        stage0_json_cache[rel] = result
        return True

    skipped_post_freeze = []
    starved_patterns = []
    diag_files = collect_sample(
        root,
        UI_DIAG_PATTERNS,
        per_pattern=3,
        accept=in_frozen_subset,
        skipped=skipped_post_freeze,
        starved=starved_patterns,
    )
    for rel in skipped_post_freeze:
        print(skip_reason[rel], flush=True)
    if starved_patterns:
        return fail_step(
            "step2:check-json",
            "every candidate of %d pattern(s) was skipped as post-freeze; nothing left to compare"
            % len(starved_patterns),
            "\n".join(starved_patterns),
        )
    run_files = collect_sample(root, RUN_PARITY_PATTERNS, per_pattern=3)
    all_json_files = diag_files + run_files

    def check_json_one(rel):
        args = ["check", "--json", "--std-root", std, rel]
        r0 = stage0_json_cache.get(rel)
        if r0 is None:
            r0 = run_cmd([stage0] + args, root)
        r1 = run_cmd([checker] + args, root)
        try:
            c0 = canonical_json_diag(r0)
            c1 = canonical_json_diag(r1)
        except Exception as exc:
            return (
                "step2:check-json",
                "invalid JSON diagnostic output on %s: %s" % (rel, exc),
                "stage0 stderr:\n%s\n%s stderr:\n%s"
                % (r0[2].decode("utf-8", "replace"), checker_label, r1[2].decode("utf-8", "replace")),
            )
        if c0 != c1:
            diff_txt = format_text_diff(
                "stage0:" + rel,
                format_canonical_diag(c0) + "\n",
                checker_label + ":" + rel,
                format_canonical_diag(c1) + "\n",
            )
            return (
                "step2:check-json",
                "check --json mismatch on %s (rc0=%d rc1=%d)" % (rel, r0[0], r1[0]),
                diff_txt,
            )
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for err_tuple in pool.map(check_json_one, all_json_files):
            if err_tuple is not None:
                return fail_step(*err_tuple)

    # 3. Verify `--emit=obj` and `.exe` build + execution parity on run sample (-O0 and -O1)
    set_step("step3")
    builds, compared, beyond = 0, 0, []
    smoke = []
    if not full:
        sys.path.insert(0, os.path.join(root, "tools"))
        import bootstrap  # noqa: E402

        smoke = list(bootstrap.STAGE0_SMOKE_SET)
    step3_items = list(enumerate(run_files + [r for r in smoke if r not in run_files]))

    def check_run_one(item):
        idx, rel = item
        local_builds = 0
        local_compared = 0
        local_beyond = []
        for opt in ("O0", "O1"):
            opt_flags = ["-O1"] if opt == "O1" else []
            for kind, emit, ext in (("obj", ["--emit=obj"], "obj"), ("exe", [], "exe")):
                out0, out1, out2 = (os.path.join(tmp, "s%d_%d_%s.%s" % (n, idx, opt, ext)) for n in (0, 1, 2))
                head = ["build"] + emit + ["--std-root", std] + opt_flags + ["-o"]
                r0 = run_cmd([stage0] + head + [out0, rel], root)
                r2 = run_cmd([stage2] + head + [out2, rel], root)
                r1 = run_cmd([axiomc1] + head + [out1, rel], root)
                local_builds += 1
                stubbed = not full and reached_stub(r1)
                if stubbed and kind == "exe" and rel in smoke:
                    return (
                        local_builds,
                        local_compared,
                        local_beyond,
                        (
                            "step3:reduced-coverage",
                            "the reduced axiomc1 reaches a stub on the stage-0 smoke program %s (-%s): the stub list is "
                            "stale" % (rel, opt),
                            r1[2].decode("utf-8", "replace"),
                        ),
                    )
                if stubbed:
                    local_beyond.append("%s -%s %s" % (rel, opt, kind))
                if r0 != r2 or (not stubbed and r1 != r2):
                    return (
                        local_builds,
                        local_compared,
                        local_beyond,
                        (
                            "step3:build-%s" % kind,
                            "build %s (%s) status/output mismatch on %s (rc0=%d rc1=%d rc2=%d)"
                            % (kind, opt, rel, r0[0], r1[0], r2[0]),
                            "stage0 err: %s\naxiomc1 err: %s\nstage2 err: %s"
                            % (
                                r0[2].decode("utf-8", "replace"),
                                r1[2].decode("utf-8", "replace"),
                                r2[2].decode("utf-8", "replace"),
                            ),
                        ),
                    )
                if not stubbed:
                    local_compared += 1
                if r2[0] != 0:
                    continue
                if not stubbed:
                    with open(out1, "rb") as f1, open(out2, "rb") as f2:
                        b1, b2 = f1.read(), f2.read()
                    if b1 != b2:
                        return (
                            local_builds,
                            local_compared,
                            local_beyond,
                            (
                                "step3:%s-bytes" % kind,
                                ".%s bytes (%s) differ between axiomc1 and stage2 on %s" % (kind, opt, rel),
                                format_bytes_diff("axiomc1." + ext, b1, "stage2." + ext, b2),
                            ),
                        )
                if kind == "exe":
                    run0 = run_cmd([out0], root)
                    run2 = run_cmd([out2], root)
                    if run0 != run2:
                        return (
                            local_builds,
                            local_compared,
                            local_beyond,
                            (
                                "step3:runtime-parity",
                                "runtime behaviour (%s) differs between stage0 and stage2 on %s (rc0=%d rc2=%d)"
                                % (opt, rel, run0[0], run2[0]),
                                format_text_diff(
                                    "stage0.stdout",
                                    run0[1].decode("utf-8", "replace"),
                                    "stage2.stdout",
                                    run2[1].decode("utf-8", "replace"),
                                ),
                            ),
                        )
        return (local_builds, local_compared, local_beyond, None)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for lb, lc, lbey, err_tuple in pool.map(check_run_one, step3_items):
            builds += lb
            compared += lc
            beyond.extend(lbey)
            if err_tuple is not None:
                return fail_step(*err_tuple)
    for item in beyond:
        print("STAGE1-PARITY beyond-reduced-bundle: %s" % item, flush=True)
    print("STAGE1-PARITY axiomc1 byte comparison: %d of %d builds" % (compared, builds), flush=True)

    # 4. Run axtest.py on representative slices with axiomc1 and stage2
    set_step("step4")
    axtest_py = os.path.join(root, "tools", "axtest.py")
    slices = [
        (
            checker_label,
            checker,
            ["run/drop/001.ax", "run/drop/002.ax", "run/drop/003.ax", "ui/parse", "parse/golden"],
        ),
    ]
    # In --full mode, selfhost/stage1/stage1_bootstrap.test already runs the stage2 slice; only run it here
    # when stage2 == axiomc1 (no separate stage2 binary) or in default (reduced) mode.
    if not full or stage2 == axiomc1:
        slices.append(
            (
                "stage2",
                stage2,
                ["conformance/programs", "run/mangle", "ui/parse", "parse/golden", "diff/"],
            )
        )
    for label, comp_bin, slice_filters in slices:
        rc, out, err = run_cmd(
            [
                sys.executable,
                axtest_py,
                "--root",
                root,
                "--compiler",
                comp_bin,
                "--exclude-requires",
                "axiom0-internal",
                "--no-cache",
                "-j",
                "2",
                "--timeout-scale",
                "%g" % timeout_scale(),
            ]
            + slice_filters,
            root,
            # Load-tolerant base budget (architect triage of T426a QA): a slice takes ~2-5 min alone but
            # exceeded 300 s on a loaded 4-core machine under a -j 2 gate; a hang is still caught.
            timeout=900,
        )
        out_str = out.decode("utf-8", "replace")
        err_str = err.decode("utf-8", "replace")
        if rc != 0 or "WEAK-NATIVE 0" not in out_str:
            return fail_step(
                "step4:axtest-%s" % label,
                "axtest slice with %s failed (rc=%d)" % (label, rc),
                "stdout:\n%s\nstderr:\n%s" % (out_str, err_str),
            )

    print(
        "STAGE1-PARITY OK mode=%s json_checked=%d run_checked=%d axiomc1_builds_compared=%d/%d"
        % ("full" if full else "reduced", len(all_json_files), len(run_files), compared, builds)
    )
    return 0


def guarded_main():
    try:
        return main()
    except StepTimeout as e:
        print(str(e), file=sys.stderr, flush=True)
        print(str(e), file=sys.stdout, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(guarded_main())
