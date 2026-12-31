#!/usr/bin/env python3
"""T599f/T599j: under a memory limit the compiler ends with
AX_ICE_OUT_OF_MEMORY and exit code 3, never a crash. Linux: ulimit -v
(RLIMIT_AS) at three sizes while checking a program that needs real
allocation. Windows: three smaller sizes as a job-object process memory limit
(the process is created suspended, assigned to the job, then resumed, so
the limit is in force before it allocates)."""
import subprocess
import sys
from pathlib import Path

compiler = Path(sys.argv[1])
tmp = Path(sys.argv[2])
tmp.mkdir(parents=True, exist_ok=True)
src = tmp / "oom_input.ax"
# Enough declarations that checking allocates well past the smallest limit.
lines = []
for i in range(4000):
    lines.append(f"struct S{i} {{ a: i64, b: i64, c: i64, d: i64 }}")
    lines.append(f"fn f{i}(x: S{i}) -> i64 {{ x.a + x.b + x.c + x.d }}")
lines.append("fn main() -> i32 { 0 }")
src.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_windows(mb):
    """Run `compiler check src` under a job-object memory limit of `mb` MB.
    Returns (exit_code, output_text)."""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class BasicLimit(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimit(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimit),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    class StartupInfo(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("lpReserved", wintypes.LPWSTR),
            ("lpDesktop", wintypes.LPWSTR),
            ("lpTitle", wintypes.LPWSTR),
            ("dwX", wintypes.DWORD),
            ("dwY", wintypes.DWORD),
            ("dwXSize", wintypes.DWORD),
            ("dwYSize", wintypes.DWORD),
            ("dwXCountChars", wintypes.DWORD),
            ("dwYCountChars", wintypes.DWORD),
            ("dwFillAttribute", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("wShowWindow", wintypes.WORD),
            ("cbReserved2", wintypes.WORD),
            ("lpReserved2", ctypes.POINTER(ctypes.c_byte)),
            ("hStdInput", wintypes.HANDLE),
            ("hStdOutput", wintypes.HANDLE),
            ("hStdError", wintypes.HANDLE),
        ]

    class ProcessInfo(ctypes.Structure):
        _fields_ = [
            ("hProcess", wintypes.HANDLE),
            ("hThread", wintypes.HANDLE),
            ("dwProcessId", wintypes.DWORD),
            ("dwThreadId", wintypes.DWORD),
        ]

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
    try:
        info = ExtendedLimit()
        info.BasicLimitInformation.LimitFlags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
        info.ProcessMemoryLimit = mb * 1024 * 1024
        # JobObjectExtendedLimitInformation = 9
        if not kernel32.SetInformationJobObject(
                job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")
        out_path = tmp / f"oom_out_{mb}.txt"
        with open(out_path, "wb") as out_file:
            handle = wintypes.HANDLE(msvcrt.get_osfhandle(out_file.fileno()))
            # Make the file handle inheritable for the child.
            kernel32.SetHandleInformation(handle, 1, 1)  # HANDLE_FLAG_INHERIT
            si = StartupInfo()
            si.cb = ctypes.sizeof(si)
            si.dwFlags = 0x100  # STARTF_USESTDHANDLES
            si.hStdOutput = handle
            si.hStdError = handle
            pi = ProcessInfo()
            cmdline = subprocess.list2cmdline([str(compiler), "check", str(src)])
            CREATE_SUSPENDED = 0x4
            if not kernel32.CreateProcessW(
                    None, ctypes.create_unicode_buffer(cmdline), None, None,
                    True, CREATE_SUSPENDED, None, None,
                    ctypes.byref(si), ctypes.byref(pi)):
                raise OSError(ctypes.get_last_error(), "CreateProcessW failed")
            try:
                if not kernel32.AssignProcessToJobObject(job, pi.hProcess):
                    raise OSError(ctypes.get_last_error(),
                                  "AssignProcessToJobObject failed")
                kernel32.ResumeThread(pi.hThread)
                WAIT_TIMEOUT = 0x102
                if kernel32.WaitForSingleObject(pi.hProcess, 120000) == WAIT_TIMEOUT:
                    kernel32.TerminateProcess(pi.hProcess, 124)
                    kernel32.WaitForSingleObject(pi.hProcess, 10000)
                    return 124, "timeout"
                code = wintypes.DWORD(0)
                kernel32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
                return code.value, out_path.read_text(
                    encoding="utf-8", errors="replace")
            finally:
                kernel32.CloseHandle(pi.hThread)
                kernel32.CloseHandle(pi.hProcess)
    finally:
        kernel32.CloseHandle(job)


# Address space on Linux (the reserved stack counts) and committed memory on Windows are not the same
# amount, so each host has its own sizes.
SIZES = (24, 32, 40) if sys.platform.startswith("win") else (96, 112, 128)
for mb in SIZES:
    if sys.platform.startswith("win"):
        returncode, out = run_windows(mb)
    else:
        import resource

        def limit(mb=mb):
            resource.setrlimit(resource.RLIMIT_AS, (mb * 1024 * 1024, mb * 1024 * 1024))

        r = subprocess.run([str(compiler), "check", str(src)],
                           capture_output=True, timeout=120, preexec_fn=limit)
        returncode = r.returncode
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
    if returncode == 0:
        continue  # limit was enough for this input; a smaller one must bite
    if returncode != 3 or "AX_ICE_OUT_OF_MEMORY" not in out or "--low-memory" not in out:
        sys.stderr.write(f"FAIL at {mb} MB: exit {returncode}, output: {out[:400]}\n")
        sys.exit(1)
    print(f"out_of_memory: {mb} MB -> message + exit 3")
    print("out_of_memory checks passed")
    sys.exit(0)

sys.stderr.write("FAIL: no limit produced the out-of-memory message\n")
sys.exit(1)
