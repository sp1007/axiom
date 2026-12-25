#!/usr/bin/env python3
"""Run a compiler build; one build at a time in the part that needs much memory.

    python build_locked.py [--need-gb 4] [--lock DIR] -- python tools/build_axiomc.py --out build --stage 3

Only stage 1 (axiom0 compiles the compiler, 3.3 to 4.6 GB) needs the machine for itself; the later stages take about 1 GB.
So the lock is taken when enough memory is free, and given back as soon as stage 1 is over (or the command ends). The
output is passed on unchanged, the exit code is the one of the command. A lock whose owner no longer runs is taken over.
"""
import argparse
import ctypes
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
STAGE1_OVER = re.compile(r"^STAGE1 OK|heavy stage (stage2|seedA)")
STAGE1_AGAIN = "rebuilding stage 1 from the complete bundle"


def free_commit_gb():
    if os.name != "nt":
        with open("/proc/meminfo", encoding="ascii") as f:
            return int(re.search(r"MemAvailable:\s+(\d+)", f.read()).group(1)) / 1048576

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("tot_phys", "avail_phys", "tot_page", "avail_page", "tot_v", "avail_v", "ext")]

    s = Status()
    s.length = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.avail_page / 2 ** 30


def alive(pid):
    if os.name != "nt":
        return os.path.exists("/proc/%d" % pid)
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return code.value == 259


class Lock(object):
    def __init__(self, path):
        self.path, self.owner, self.held = path, os.path.join(path, "pid"), False

    def take(self):
        """True when the lock is ours now."""
        try:
            os.mkdir(self.path)
        except FileExistsError:
            try:
                with open(self.owner, encoding="ascii") as f:
                    dead = not alive(int(f.read()))
            except (OSError, ValueError):
                return False
            if dead:
                print("build_locked: the owner of the lock is gone, lock removed", flush=True)
                self._remove()
            return False
        with open(self.owner, "w", encoding="ascii") as f:
            f.write(str(os.getpid()))
        self.held = True
        return True

    def _remove(self):
        try:
            os.remove(self.owner)
            os.rmdir(self.path)
        except OSError:
            pass

    def release(self):
        if self.held:
            self.held = False
            self._remove()


def main():
    ap = argparse.ArgumentParser(description="Run a compiler build; one stage 1 at a time")
    ap.add_argument("--need-gb", type=float, default=4.0, help="free commit memory to wait for (complete stage 1: 6)")
    ap.add_argument("--lock", default=os.path.join(ROOT, "_workspaces", "artifacts", "BUILD-LOCK"))
    ap.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args()
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd:
        ap.error("no command")
    lock, start = Lock(args.lock), time.time()
    while not (free_commit_gb() >= args.need_gb and lock.take()):
        time.sleep(3)
    print("build_locked: started after %.0f s of waiting, %.1f GB free" % (time.time() - start, free_commit_gb()), flush=True)
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUNBUFFERED="1"))
        for raw in p.stdout:
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
            text = raw.decode("utf-8", "replace")
            if lock.held and STAGE1_OVER.search(text):
                lock.release()
                print("build_locked: stage 1 is over, lock given back", flush=True)
            elif STAGE1_AGAIN in text:
                lock.take()
        return p.wait()
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
