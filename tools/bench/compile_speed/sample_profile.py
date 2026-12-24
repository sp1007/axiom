#!/usr/bin/env python3
"""sample_profile - which functions of the compiler spend the time (T799). Windows only.

    python tools/bench/compile_speed/sample_profile.py record OUT.pkl [--ms 10] -- COMPILER build FILE -o OUT.exe -O1 ...
    python tools/bench/compile_speed/sample_profile.py report OUT.pkl --obj COMPILER.obj [--exe COMPILER.exe]
                                                       [--from SEC] [--to SEC] [--top N] [--callers FUNCTION ...]

`record` runs the command and stops its first thread every few milliseconds to read the instruction pointer and the
frame-pointer chain; the target needs no preparation. Images of the Axiom compiler have no symbol table, so `report`
takes the names from the object file of the same source built by the same compiler with the same flags and
`--emit=obj` (code of both starts at the same place; a check on the bytes refuses a file that does not match).
--from/--to select CPU seconds of the run, to look at one stage. Self = the sample is in the function itself;
inclusive = the function is anywhere on the stack. Python 3 standard library only.
"""
import argparse
import bisect
import collections
import ctypes
import os
import pickle
import struct
import subprocess
import sys
import time

STACK_BYTES = 131072
MAX_FRAMES = 1000
CTX_SIZE, CTX_FLAGS, CTX_RSP, CTX_RBP, CTX_RIP = 1232, 48, 152, 160, 248


def record(out, ms, cmd):
    from ctypes import wintypes as w

    class ThreadEntry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("tid", w.DWORD), ("pid", w.DWORD),
                    ("base", w.LONG), ("delta", w.LONG), ("flags", w.DWORD)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    nt = ctypes.WinDLL("ntdll")
    k.CreateToolhelp32Snapshot.restype = k.OpenThread.restype = w.HANDLE
    k.Thread32First.argtypes = k.Thread32Next.argtypes = [w.HANDLE, ctypes.c_void_p]
    k.SuspendThread.argtypes = k.ResumeThread.argtypes = k.CloseHandle.argtypes = [w.HANDLE]
    k.GetThreadContext.argtypes = [w.HANDLE, ctypes.c_void_p]
    k.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.c_void_p] * 4
    nt.NtQueryInformationProcess.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG, ctypes.c_void_p]
    ctypes.WinDLL("winmm").timeBeginPeriod(1)
    p = subprocess.Popen(cmd)
    h = int(p._handle)

    def cpu():
        t = [ctypes.c_uint64() for _ in range(4)]
        k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
        return (t[2].value + t[3].value) / 1e7

    info = (ctypes.c_uint64 * 6)()
    nt.NtQueryInformationProcess(h, 0, info, 48, None)
    base = ctypes.c_uint64()
    k.ReadProcessMemory(h, info[1] + 0x10, ctypes.byref(base), 8, None)   # PEB.ImageBaseAddress
    base = base.value
    snap, te, tid = k.CreateToolhelp32Snapshot(4, 0), ThreadEntry(), 0
    te.size = ctypes.sizeof(te)
    ok = k.Thread32First(snap, ctypes.byref(te))
    while ok and not tid:
        tid = te.tid if te.pid == p.pid else 0
        ok = k.Thread32Next(snap, ctypes.byref(te))
    k.CloseHandle(snap)
    th = k.OpenThread(0x1FFFFF, False, tid)
    raw = ctypes.create_string_buffer(CTX_SIZE + 16)
    ctx = (ctypes.addressof(raw) + 15) & ~15
    buf = ctypes.create_string_buffer(STACK_BYTES)
    samples = []
    while p.poll() is None:
        time.sleep(ms / 1000.0)
        if k.SuspendThread(th) == 0xFFFFFFFF:
            continue
        ctypes.memset(ctx, 0, CTX_SIZE)
        ctypes.c_uint32.from_address(ctx + CTX_FLAGS).value = 0x100003   # control and integer registers
        good = k.GetThreadContext(th, ctx)
        rip, rsp, rbp = (ctypes.c_uint64.from_address(ctx + o).value for o in (CTX_RIP, CTX_RSP, CTX_RBP))
        got, size = ctypes.c_size_t(0), STACK_BYTES
        while good and size >= 256 and not k.ReadProcessMemory(h, rsp, buf, size, ctypes.byref(got)):
            size //= 2
        k.ResumeThread(th)
        if not good:
            continue
        n = got.value // 8
        words, frames, q = struct.unpack_from("<%dQ" % n, buf), [], rbp - rsp
        while 0 <= q and q % 8 == 0 and q // 8 + 1 < n and len(frames) < MAX_FRAMES:
            frames.append(words[q // 8 + 1] - base)
            up = words[q // 8] - rsp
            if up <= q:
                break
            q = up
        samples.append((cpu(), rip - base, tuple(frames)))
    with open(out, "wb") as f:
        pickle.dump({"samples": samples, "cpu": cpu(), "exe": cmd[0], "cmd": cmd}, f)
    print("exit %d, cpu %.1f s, %d samples -> %s" % (p.returncode, cpu(), len(samples), out))
    return p.returncode


def object_symbols(path):
    """Sorted [(offset, name)] of the .text section, and its bytes."""
    with open(path, "rb") as f:
        b = f.read()
    _, nsec, _, symoff, nsym = struct.unpack_from("<HHIII", b, 0)
    strings, text = symoff + nsym * 18, None
    for s in range(nsec):
        o = 20 + s * 40
        if b[o:o + 8].rstrip(b"\0") == b".text":
            size, off = struct.unpack_from("<II", b, o + 16)
            text = (s + 1, b[off:off + size])
    if text is None:
        raise SystemExit("sample_profile: no .text section in %s" % path)
    syms, i = [], 0
    while i < nsym:
        o = symoff + i * 18
        zero, stroff = struct.unpack_from("<II", b, o)
        name = b[strings + stroff:b.index(b"\0", strings + stroff)] if zero == 0 else b[o:o + 8].rstrip(b"\0")
        value, sec, _, _, aux = struct.unpack_from("<IhHBB", b, o + 8)
        if sec == text[0]:
            syms.append((value, name.decode("utf-8", "replace")))
        i += 1 + aux
    return sorted(syms), text[1]


def exe_text(path):
    with open(path, "rb") as f:
        b = f.read()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    nsec, opt = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]
    for s in range(nsec):
        o = pe + 24 + opt + s * 40
        if b[o:o + 8].rstrip(b"\0") == b".text":
            _, rva, size, off = struct.unpack_from("<IIII", b, o + 8)
            return rva, b[off:off + size]
    raise SystemExit("sample_profile: no .text section in %s" % path)


def report(o):
    with open(o.data, "rb") as f:
        d = pickle.load(f)
    syms, text = object_symbols(o.obj)
    starts = [a for a, _ in syms]
    rva, image = exe_text(o.exe or d["exe"])
    # Bytes outside relocations are equal in both files; compare the first 16 of a few hundred functions.
    probe = [a for a in starts[:: max(1, len(starts) // 300)] if a + 16 <= len(text)]
    same = sum(text[a:a + 16] == image[a:a + 16] for a in probe)
    if not probe or same < 0.9 * len(probe):
        raise SystemExit("sample_profile: %s is not the object of this program (%d of %d probes equal)" % (o.obj, same, len(probe)))

    def name(addr):
        x = addr - rva
        i = bisect.bisect_right(starts, x) - 1
        return syms[i][1] if i >= 0 and x < len(text) else "(outside)"

    chosen = [s for s in d["samples"] if o.lo <= s[0] < o.hi]
    if not chosen:
        raise SystemExit("sample_profile: no samples in this interval (the run took %.1f s of CPU)" % d["cpu"])
    self_n, incl, callers = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for _, rip, frames in chosen:
        chain = [name(rip)] + [name(a) for a in frames]
        self_n[chain[0]] += 1
        for f in set(chain):
            incl[f] += 1
        for f in o.callers:
            if f in chain:
                i = chain.index(f)
                callers[f][" < ".join(chain[i:i + 4])] += 1
    pct = 100.0 / len(chosen)
    print("%d samples of %d, run of %.1f s CPU" % (len(chosen), len(d["samples"]), d["cpu"]))
    for title, table in (("self", self_n), ("incl.", incl)):
        print("%7s  %s" % (title, "function"))
        for f, n in table.most_common(o.top):
            print("%6.1f%%  %s" % (n * pct, f))
    for f in o.callers:
        print("callers of %s" % f)
        for c, n in callers[f].most_common(8):
            print("%6.1f%%  %s" % (n * pct, c))
    return 0


def main(argv):
    if argv and argv[0] == "record":
        cut = argv.index("--") if "--" in argv else len(argv)
        ap = argparse.ArgumentParser(prog="sample_profile record")
        ap.add_argument("out")
        ap.add_argument("--ms", type=float, default=10.0)
        o = ap.parse_args(argv[1:cut])
        if not argv[cut + 1:]:
            ap.error("give the command after `--`")
        if os.name != "nt":
            ap.error("sampling uses the Windows debug API; on Linux use `perf record --call-graph fp`")
        return record(o.out, o.ms, argv[cut + 1:])
    if argv and argv[0] == "report":
        ap = argparse.ArgumentParser(prog="sample_profile report")
        ap.add_argument("data")
        ap.add_argument("--obj", required=True)
        ap.add_argument("--exe", help="the profiled program (default: the one that was recorded)")
        ap.add_argument("--from", dest="lo", type=float, default=0.0)
        ap.add_argument("--to", dest="hi", type=float, default=float("inf"))
        ap.add_argument("--top", type=int, default=25)
        ap.add_argument("--callers", nargs="*", default=[])
        return report(ap.parse_args(argv[1:]))
    print(__doc__)
    return 0 if argv and argv[0] in ("-h", "--help") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
