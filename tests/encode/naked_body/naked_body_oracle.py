#!/usr/bin/env python3
"""T534c (E13.1): a `@naked` body keeps its control flow (AXS-FRE-013, REQ-OWNER-014).

`@naked pub unsafe fn spin() -> never { loop {} }` once compiled to zero bytes, so execution fell
into the next function. This oracle checks, with GNU `objdump` as the independent reader:

  1. The exact emitted bytes of every divergent or empty-epilogue naked body that can be emitted
     without a frame (`loop {}`, a loop around `asm`, `asm` then `loop {}`, a loop that breaks
     through `asm`, a zero-argument call of a `-> never` function as tail and as statement, a call
     of an ordinary function, an `asm`-only body, an empty `()` body, a bare `return;`), at -O0
     and -O1, COFF (`--target x86_64-windows`) and ELF (`--target x86_64-linux`). `loop {}` is
     exactly one self-jump. Call sites carry a relocation to the callee.
  2. Divergent `extern "interrupt"` bodies (`loop {}`, `while true {}`, empty) are non-empty,
     keep their jump and end in `iretq`.
  3. Every naked body that cannot be emitted without a frame is refused with
     AX_TYPE_INVALID_NAKED_FN and a message that says what to write instead (`while true {}`,
     `if`/`else` around `asm`, a call with arguments, `panic`/`unreachable`, `asm` operands, an
     `asm`-only `-> never` body, a `-> never` call as a statement, an empty `-> never` body, a
     returned/break value, an assignment, a tail value).
  4. A naked loop that leaves through `asm` runs natively at -O0/-O1 with exact stdout and exit
     code; the interpreter oracle refuses the `asm`. Naked bodies without `asm` (loop-break,
     zero-argument call, empty) agree between the interpreter and native -O0/-O1 on stdout and
     exit code, with a counter proving the call really ran.

Python 3 standard library only. A missing `objdump` is a FAIL.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class OracleError(Exception):
    pass


def find_objdump():
    path_env = os.environ.get("PATH", "")
    msys_bin = r"C:\msys64\ucrt64\bin"
    if os.path.isdir(msys_bin) and msys_bin not in path_env:
        path_env = msys_bin + os.pathsep + path_env
    for name in ("objdump", "objdump.exe"):
        found = shutil.which(name, path=path_env)
        if found:
            return found
    raise OracleError("mandatory external tool not found in PATH: objdump")


def run(cmd, expect_rc=0):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
    out = r.stdout.decode("utf-8", "replace")
    err = r.stderr.decode("utf-8", "replace")
    if expect_rc is not None and r.returncode != expect_rc:
        raise OracleError(
            "command %s: rc=%d (expected %d)\nstdout: %s\nstderr: %s"
            % (cmd, r.returncode, expect_rc, out[:800], err[:800])
        )
    return r.returncode, out, err


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def function_bytes(objdump, obj):
    """Map function name -> emitted bytes, from `objdump -dr` (independent reader).

    Trailing single-byte `nop` alignment padding before the next function is trimmed; no function
    checked here legitimately ends in a `nop`.
    """
    _rc, out, _err = run([objdump, "-dr", "-M", "intel", str(obj)])
    funcs = {}
    relocs = {}
    cur = None
    for line in out.splitlines():
        m = re.match(r"^[0-9a-f]+ <([^>]+)>:$", line)
        if m:
            cur = m.group(1)
            funcs[cur] = bytearray()
            relocs[cur] = []
            continue
        if cur is None:
            continue
        m = re.match(r"^\s+[0-9a-f]+:\t((?:[0-9a-f]{2} )+)", line)
        if m:
            funcs[cur] += bytes(int(b, 16) for b in m.group(1).split())
            continue
        m = re.match(r"^\s+[0-9a-f]+:\s+(?:IMAGE_REL_AMD64_\w+|R_X86_64_\w+)\s+(\S+)", line)
        if m:
            relocs[cur].append(m.group(1))
    for name in funcs:
        while funcs[name].endswith(b"\x90"):
            funcs[name] = funcs[name][:-1]
    return {k: bytes(v) for k, v in funcs.items()}, relocs


# Exact bytes. A call is `sub rsp, 40; call rel32; add rsp, 40` (shadow space + alignment on the
# naked entry stack); the rel32 field is zero in the object and relocated to the callee.
CALL = bytes.fromhex("4883ec28") + b"\xe8\x00\x00\x00\x00" + bytes.fromhex("4883c428")
EXACT = {
    "nb_loop": bytes.fromhex("e9fbffffff"),
    "nb_loop_asm": bytes.fromhex("90e9faffffff"),
    "nb_asm_loop": bytes.fromhex("90e9fbffffff"),
    "nb_loop_break_asm": bytes.fromhex("90c3c3"),
    # T599v: after a `-> never` call the continuation is `unreachable`, which traps with `ud2`
    # (0F 0B) instead of returning: a callee that returns after all must not fall through.
    "nb_call_never_tail": CALL + bytes.fromhex("0f0b"),
    "nb_call_never_stmt": CALL + bytes.fromhex("0f0b"),
    "nb_call_unit_stmt": CALL + b"\xc3\xc3",
    "nb_continue": bytes.fromhex("e9fbffffff"),
    "nb_asm_ret": b"\xc3\xc3",
    "nb_empty": b"\xc3",
    "nb_return": b"\xc3",
}
CALL_RELOCS = {
    "nb_call_never_tail": "spin_target",
    "nb_call_never_stmt": "spin_target",
    "nb_call_unit_stmt": "unit_target",
}


def check_bodies(compiler, std_args, tmp, objdump, here):
    src = here / "bodies.ax.in"
    for target in ("x86_64-windows", "x86_64-linux"):
        for opt in ("-O0", "-O1"):
            obj = tmp / ("bodies_%s%s.obj" % (target, opt))
            run(
                [compiler, "build"]
                + std_args
                + ["--profile", "freestanding", "--target", target, opt, "--emit", "obj",
                   "-o", str(obj), str(src)]
            )
            funcs, relocs = function_bytes(objdump, obj)
            for name, want in EXACT.items():
                got = funcs.get(name)
                expect(
                    got == want,
                    "%s %s: %s bytes %s, expected %s (a divergent naked body must not be empty)"
                    % (target, opt, name, got.hex(" ") if got is not None else "<missing>",
                       want.hex(" ")),
                )
            for name, callee in CALL_RELOCS.items():
                expect(
                    any(r == callee or r.startswith(callee + "-") for r in relocs.get(name, [])),
                    "%s %s: %s has no call relocation to %s (relocs: %s)"
                    % (target, opt, name, callee, relocs.get(name)),
                )
            for name in ("nb_irq_loop", "nb_irq_while", "nb_irq_empty"):
                got = funcs.get(name)
                expect(got, "%s %s: %s is empty or missing" % (target, opt, name))
            # The empty handler returns through iretq. A divergent handler keeps its jump; its
            # iretq epilogue is unreachable and -O1 may drop it, so it is not required there.
            expect(
                funcs["nb_irq_empty"].endswith(bytes.fromhex("48cf")),
                "%s %s: nb_irq_empty must end in iretq, bytes end %s"
                % (target, opt, funcs["nb_irq_empty"][-8:].hex(" ")),
            )
            expect(
                bytes.fromhex("e9fbffffff") in funcs["nb_irq_loop"],
                "%s %s: nb_irq_loop has no self-jump: %s"
                % (target, opt, funcs["nb_irq_loop"].hex(" ")),
            )
            expect(
                b"\xe9" in funcs["nb_irq_while"] or b"\x0f\x84" in funcs["nb_irq_while"],
                "%s %s: nb_irq_while has no jump: %s"
                % (target, opt, funcs["nb_irq_while"].hex(" ")),
            )


INVALID = [
    ("while_true",
     "@naked pub unsafe fn f() { while true {} }",
     "write loop { ... } with break"),
    ("if_else_asm",
     '@naked pub unsafe fn f() {\n if true { unsafe asm("nop"); } else { unsafe asm("ret"); }\n}',
     "put the condition and branch in unsafe asm"),
    ("call_with_arg",
     "pub unsafe fn g(x: u64) -> never { loop {} }\n"
     "@naked pub unsafe fn f() -> never { unsafe { g(1u64) } }",
     "only a direct zero-argument call is emitted"),
    ("panic_stmt",
     'use std.core.panics.panic\n@naked pub unsafe fn f() { panic("x"); }',
     "write loop {} or a trap in unsafe asm"),
    ("unreachable_stmt",
     "@intrinsic fn unreachable() {}\n@naked pub unsafe fn f() { unreachable(); }",
     "write loop {} or a trap in unsafe asm"),
    ("asm_operands",
     '@naked pub unsafe fn f(p: *mut u64) { unsafe asm("mov rax, 7", out("rax") *p, clobbers("flags")); }',
     "use the registers directly in the asm template"),
    ("asm_only_never",
     '@naked pub unsafe fn f() -> never { unsafe asm("nop"); }',
     "unsafe asm alone does not diverge, so add loop {} after it"),
    ("call_never_stmt_in_never",
     "pub unsafe fn g() -> never { loop {} }\n"
     "@naked pub unsafe fn f() -> never { unsafe { g(); } }",
     "write g() not g();"),
    ("empty_never",
     "@naked pub unsafe fn f() -> never {}",
     "end it with loop {} or a tail call"),
    ("return_value",
     "@naked pub unsafe fn f() -> u64 { return 42u64; }",
     "put the value in rax and ret in unsafe asm"),
    ("break_value",
     "@naked pub unsafe fn f() -> u64 { loop { break 42u64; } }",
     "put the value in rax and ret in unsafe asm"),
    ("assign_global",
     "static mut TICKS: u64 = 0u64;\n"
     "@naked pub unsafe fn f() { unsafe { TICKS = TICKS + 1u64; } }",
     "write this in unsafe asm(...) or remove @naked"),
    ("while_false",
     "@naked pub unsafe fn f() { while false {} }",
     "write loop { ... } with break"),
    ("if_true_asm",
     '@naked pub unsafe fn f() { if true { unsafe asm("nop"); } }',
     "put the condition and branch in unsafe asm"),
    ("match_asm",
     '@naked pub unsafe fn f() { match 1 { 1 => { unsafe asm("nop"); } _ => { unsafe asm("ret"); } } }',
     "put the condition and branch in unsafe asm"),
    ("tail_value",
     "@naked pub unsafe fn f(p: u64) -> u64 { p }",
     "write this in unsafe asm(...) or remove @naked"),
]


def check_invalid(compiler, std_args, tmp):
    for name, body, want in INVALID:
        src = tmp / (name + ".ax")
        src.write_text(
            "module naked_body_%s\n%s\n@entry pub fn _start() -> i32 { return 0i32; }\n"
            % (name, body),
            encoding="utf-8",
            newline="\n",
        )
        for opt in ("-O0", "-O1"):
            rc, out, err = run(
                [compiler, "build"]
                + std_args
                + ["--profile", "freestanding", opt, "--emit", "obj",
                   "-o", str(tmp / (name + ".obj")), str(src)],
                expect_rc=None,
            )
            text = out + err
            expect(rc != 0, "%s %s: build succeeded, expected a refusal" % (name, opt))
            expect(
                "AX_TYPE_INVALID_NAKED_FN" in text,
                "%s %s: refusal is not AX_TYPE_INVALID_NAKED_FN:\n%s" % (name, opt, text[:600]),
            )
            expect(
                want in text,
                "%s %s: diagnostic does not say what to write (%r):\n%s"
                % (name, opt, want, text[:600]),
            )


def check_run(compiler, std_args, tmp, here):
    # A loop that leaves through asm: native legs compare exact output; the oracle refuses asm.
    leave = here / "run_leave.ax.in"
    for opt in ("-O0", "-O1"):
        exe = tmp / ("run_leave" + opt)
        run([compiler, "build"] + std_args + [opt, "-o", str(exe), str(leave)])
        rc, out, err = run([str(exe)], expect_rc=None)
        expect(rc == 42, "run_leave %s: exit %d, expected 42 (%s)" % (opt, rc, err[:300]))
        expect(
            out == "Xin chào thế giới\n",
            "run_leave %s: stdout %r, expected the greeting" % (opt, out),
        )
    rc, out, err = run(
        [compiler, "run", "--interp"] + std_args + [str(leave)], expect_rc=None
    )
    expect(rc != 0, "run_leave --interp: succeeded, expected the oracle to refuse asm")
    expect(
        "AX_VERIFY_INLINE_ASM_IN_ORACLE" in out + err,
        "run_leave --interp: refusal is not AX_VERIFY_INLINE_ASM_IN_ORACLE:\n%s"
        % (out + err)[:600],
    )

    # Bodies without asm: interpreter and native agree on the observable result.
    agree = here / "run_agree.ax.in"
    rc, out, err = run(
        [compiler, "run", "--interp"] + std_args + [str(agree)], expect_rc=None
    )
    expect(rc == 42, "run_agree --interp: exit %d, expected 42 (%s)" % (rc, err[:300]))
    expect(out == "count=2\n", "run_agree --interp: stdout %r, expected count=2" % out)
    for opt in ("-O0", "-O1"):
        exe = tmp / ("run_agree" + opt)
        run([compiler, "build"] + std_args + [opt, "-o", str(exe), str(agree)])
        rc, out, err = run([str(exe)], expect_rc=None)
        expect(rc == 42, "run_agree %s: exit %d, expected 42 (%s)" % (opt, rc, err[:300]))
        expect(
            out == "count=2\n",
            "run_agree %s: stdout %r, expected count=2 (the naked call must really run)"
            % (opt, out),
        )


def main(argv):
    if len(argv) < 4:
        print("usage: naked_body_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="naked-body-", dir=str(tmp_root)))
    here = Path(__file__).resolve().parent
    objdump = find_objdump()
    std_args = []
    std_dir = root / "std"
    if std_dir.is_dir():
        std_args = ["--std-root", str(std_dir)]
    try:
        check_bodies(compiler, std_args, tmp, objdump, here)
        check_invalid(compiler, std_args, tmp)
        check_run(compiler, std_args, tmp, here)
    except OracleError as e:
        print("NAKED-BODY FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("NAKED-BODY ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
