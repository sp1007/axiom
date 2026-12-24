#!/usr/bin/env python3
"""mem_limit - run a command with a limit on the memory it may commit (T799). Windows only.

    python tools/bench/compile_speed/mem_limit.py LIMIT_MB COMMAND [ARG ...]      (0 = no limit, only report the peak)

Shows how a program behaves when memory runs out, without taking memory from anybody else: the limit belongs to a job
object that holds this one process. Prints the exit code, the peak commit and the last output lines; exits 0 when the
command exited 0, else 1. Python 3 standard library only.
"""
import ctypes
import subprocess
import sys

CREATE_SUSPENDED = 0x4
EXTENDED_LIMIT_INFORMATION = 9
LIMIT_PROCESS_MEMORY = 0x100


class _Basic(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32),
                ("min_ws", ctypes.c_size_t), ("max_ws", ctypes.c_size_t), ("active", ctypes.c_uint32),
                ("affinity", ctypes.c_size_t), ("priority", ctypes.c_uint32), ("scheduling", ctypes.c_uint32)]


class _Extended(ctypes.Structure):
    _fields_ = [("basic", _Basic), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


def main(argv):
    if len(argv) < 2 or not argv[0].isdigit():
        print(__doc__)
        return 2
    limit = int(argv[0])
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = ctypes.c_void_p
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.QueryInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    job, info = k.CreateJobObjectW(None, None), _Extended()
    if limit:
        info.basic.flags = LIMIT_PROCESS_MEMORY
        info.process_memory = limit << 20
    if not k.SetInformationJobObject(job, EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), ctypes.sizeof(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    p = subprocess.Popen(argv[1:], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=CREATE_SUSPENDED)
    handle = ctypes.c_void_p(int(p._handle))
    if not k.AssignProcessToJobObject(job, handle):
        error = ctypes.WinError(ctypes.get_last_error())
        p.kill()
        raise error
    ctypes.WinDLL("ntdll").NtResumeProcess(handle)
    out = p.communicate()[0].decode("utf-8", "replace").strip().splitlines()
    k.QueryInformationJobObject(job, EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), ctypes.sizeof(info), None)
    print("limit %s: exit 0x%x, peak commit %.0f MB" % ("%d MB" % limit if limit else "none", p.returncode & 0xFFFFFFFF, info.peak_process / 1048576.0))
    for line in out[-5:]:
        print("  " + line)
    return 0 if p.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
