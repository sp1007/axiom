#!/usr/bin/env python3
"""What differs between the hosts the Axiom test tools run on (T651c, ADR-0068 D7). Standard library only.

Executable names, the default compiler path, the peak memory of a child process, and running a Linux program: directly
on a Linux x86-64 host, through `wsl.exe --exec` on Windows. `wsl.exe -- bash -c` is never used (it expands `$` twice).

Settings (environment):
    AXIOM_WSL_DISTRO   WSL distribution to use (default: the default distribution)
    AXIOM_WSL          the `wsl.exe` program (a path; a `.py` file is run with python; `none`: there is no WSL)

A test oracle whose Linux part cannot run must report SKIP, never PASS: check what can be checked on this host, then
call `hostenv.skip(reason)` (it prints `SKIP: <reason>` and exits 77; axtest shows the test as SKIP).
"""

import atexit
import os
import platform
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

WINDOWS = os.name == "nt"
EXE_SUFFIX = ".exe" if WINDOWS else ""
HOST_TRIPLE = "x86_64-pc-windows-msvc" if WINDOWS else "x86_64-unknown-linux-gnu"
WSL_ENV = "AXIOM_WSL"
DISTRO_ENV = "AXIOM_WSL_DISTRO"
SKIP_EXIT = 77
SKIP_PREFIX = b"SKIP: "


def exe_name(stem):
    return stem + EXE_SUFFIX


def default_compiler_arg(name="axiomc2"):
    """Default compiler, relative to the repository root. `axiom0` emits PE only, so there is none on Linux and every
    tool falls back to `build/axiomc2`."""
    return "build/%s.exe" % name if WINDOWS else "build/axiomc2"


def skip(reason):
    """For test oracles: end with "this could not be checked here"."""
    sys.stdout.flush()
    sys.stdout.buffer.write(b"\n" + SKIP_PREFIX + " ".join(str(reason).split()).encode("utf-8") + b"\n")
    sys.stdout.flush()
    sys.exit(SKIP_EXIT)


def skip_reason(rc, out):
    """The reason of an oracle that ended with `skip()`, else None (exit 77 alone is an ordinary exit code)."""
    if rc != SKIP_EXIT:
        return None
    lines = out.rstrip(b"\r\n").split(b"\n")
    last = lines[-1].rstrip(b"\r") if lines else b""
    if not last.startswith(SKIP_PREFIX):
        return None
    return last[len(SKIP_PREFIX):].decode("utf-8", "replace")


# ----------------------------------------------------------------------------------------------
# Targets and the Linux runner
# ----------------------------------------------------------------------------------------------

def _target_words(target):
    return (target or "").lower().split("-")


def is_linux_target(target):
    return "linux" in _target_words(target)


def is_windows_target(target):
    return "windows" in _target_words(target)


# Runs inside Linux (under WSL): argv = token, seconds, env count, NAME=value..., program, args...
# wsl.exe's exit status alone proves nothing: it is 1 when the exec inside the distribution fails, and it reports a death
# by signal N as exit status N. So the wrapper ends every run it completes with a marker on its own stderr:
# `\x01AXRUN <token> X <status>`, `S <signal>` or `E <why the program did not start>`. The token is random per run, so
# the program's output cannot imitate the marker. No marker means the run is a runner failure. The wrapper also ends the
# program if wsl.exe was killed on a timeout and could not take it along.
_WRAPPER = r"""
import os, signal, subprocess, sys, threading, time
signal.signal(signal.SIGCHLD, signal.SIG_DFL)
token, secs, n = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
env = dict(os.environ)
env.update(a.split("=", 1) for a in sys.argv[4:4 + n])
def done(what, status):
    data = b"\x01AXRUN " + token.encode() + b" " + what + b"\n"
    os.set_blocking(2, True)
    while data:
        data = data[os.write(2, data):]
    os._exit(status)
def forward(source, fd):
    while True:
        data = os.read(source.fileno(), 65536)
        if not data:
            return
        while data:
            data = data[os.write(fd, data):]
os.set_blocking(1, True)
os.set_blocking(2, True)
end = time.monotonic() + secs
try:
    p = subprocess.Popen(sys.argv[4 + n:], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
except OSError as e:
    done(b"E " + " ".join(str(e).split()).encode("utf-8", "replace"), 127)
# as on a Linux host, the run ends when both streams are closed (a child of the program may still be writing)
readers = [threading.Thread(target=forward, args=a, daemon=True) for a in ((p.stdout, 1), (p.stderr, 2))]
for t in readers:
    t.start()
try:
    rc = p.wait(secs if secs > 0 else None)
except subprocess.TimeoutExpired:
    p.kill()
    rc = p.wait()
for t in readers:
    t.join(max(0.0, end - time.monotonic()) if secs > 0 else None)
    if t.is_alive():
        os._exit(1)          # an output never closed: no marker
if rc < 0:
    done(b"S %d" % -rc, 128 - rc)
done(b"X %d" % rc, rc)
"""


class NoLinuxRunner(Exception):
    pass


class LinuxRunner:
    """How Linux programs run here: `kind` is `native`, `wsl` or None (then `reason` says why)."""

    def __init__(self, kind, reason="", wsl=()):
        self.kind = kind
        self.reason = reason
        self.wsl = list(wsl)          # command prefix up to and excluding `--exec`
        self._mounts = {}

    def __bool__(self):
        return self.kind is not None

    def path(self, path):
        """The path of a host file as the Linux side sees it."""
        if self.kind != "wsl":
            return str(path)
        full = os.path.abspath(str(path))
        drive, rest = os.path.splitdrive(full)
        if len(drive) != 2 or drive[1] != ":":
            raise NoLinuxRunner("WSL cannot reach %s (not on a drive letter)" % full)
        letter = drive[0].lower()
        if letter not in self._mounts:
            # the automount root is configurable: ask once per drive
            r = subprocess.run(self.wsl + ["--exec", "wslpath", "-a", letter.upper() + ":/"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            text = r.stdout.decode("utf-8", "replace").strip()
            self._mounts[letter] = text if r.returncode == 0 and text.startswith("/") else "/mnt/%s/" % letter
        return self._mounts[letter].rstrip("/") + "/" + rest.replace("\\", "/").lstrip("/")

    def command(self, path, args=(), env=None, timeout=None):
        """(argv, environment for the host process or None, token) that runs the Linux program `path`. `env` holds the
        variables of the program in addition to its usual environment. Pass the token and the finished process to
        `decode`."""
        env = dict(env or {})
        if self.kind == "native":
            full = None
            if env:
                full = dict(os.environ)
                full.update(env)
            return [str(path)] + list(args), full, None
        if self.kind != "wsl":
            raise NoLinuxRunner(self.reason)
        token = secrets.token_hex(16)
        inner = 0 if timeout is None else timeout + 5
        pairs = ["%s=%s" % kv for kv in sorted(env.items())]
        return (self.wsl + ["--exec", "python3", "-I", "-c", _WRAPPER, token, repr(float(inner)), str(len(pairs))]
                + pairs + [self.path(path)] + list(args)), None, token

    def decode(self, token, rc, err):
        """(exit status as on Linux: negative for a signal, stderr of the program, failure or None). `failure` says why
        there is no status of the program: it did not start, or nothing proves that it ran to its end."""
        if self.kind != "wsl":
            return rc, err, None          # the operating system itself reported a failed start and the status
        head = b"\x01AXRUN " + token.encode() + b" "
        at = err.rfind(head)
        end = err.find(b"\n", at + len(head)) if at >= 0 else -1
        if end >= 0:
            kind, _, value = err[at + len(head):end].partition(b" ")
            rest = err[:at] + err[end + 1:]
            if kind == b"E" and rc == 127:
                return rc, rest, value.decode("utf-8", "replace")
            if kind == b"X" and value.isdigit() and rc == int(value):
                return rc, rest, None
            if kind == b"S" and value.isdigit() and rc == 128 + int(value):
                return -int(value), rest, None
        # wsl.exe writes its own messages in UTF-16
        said = " ".join(err.replace(b"\0", b"").decode("utf-8", "replace").split())
        return rc, err, "the Linux runner failed (wsl.exe exit status %s, no valid completion marker): %s" % (
            rc, said[-200:] or "no message")


def _wsl_command():
    text = os.environ.get(WSL_ENV)
    if text is not None:
        if text.strip().lower() in ("", "none"):
            return None
        if text.lower().endswith(".py"):
            return [sys.executable, text]
        return [shutil.which(text) or text]
    found = shutil.which("wsl.exe")
    return [found] if found else None


def _probe_linux_runner():
    if not WINDOWS:
        if sys.platform.startswith("linux") and platform.machine().lower() in ("x86_64", "amd64"):
            return LinuxRunner("native")
        return LinuxRunner(None, "host is %s %s, not x86-64 Linux" % (sys.platform, platform.machine()))
    cmd = _wsl_command()
    if cmd is None:
        return LinuxRunner(None, "wsl.exe not found")
    distro = os.environ.get(DISTRO_ENV)
    if distro:
        cmd = cmd + ["-d", distro]
    what = "distribution %s" % distro if distro else "the default distribution"
    try:
        r = subprocess.run(cmd + ["--exec", "python3", "-I", "-c", "import platform;print(platform.machine())"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return LinuxRunner(None, "WSL does not start: %s" % type(e).__name__)
    if r.returncode != 0:
        # wsl.exe writes its own messages in UTF-16
        msg = (r.stdout + r.stderr).replace(b"\0", b"").decode("utf-8", "replace").split("\n")[0].strip()
        return LinuxRunner(None, "no usable WSL distribution with python3 (%s): %s" % (what, msg[:160]))
    machine = r.stdout.decode("utf-8", "replace").strip()
    if machine != "x86_64":
        return LinuxRunner(None, "WSL %s is %s, not x86_64" % (what, machine or "unknown"))
    return LinuxRunner("wsl", wsl=cmd)


_RUNNERS = {}
_RUNNERS_LOCK = threading.Lock()


def linux_runner():
    """The Linux runner of this host, probed once per setting."""
    key = (os.environ.get(WSL_ENV), os.environ.get(DISTRO_ENV))
    with _RUNNERS_LOCK:
        if key not in _RUNNERS:
            _RUNNERS[key] = _probe_linux_runner()
        return _RUNNERS[key]


def run_target_program(target, path, args=(), env=None, cwd=None, stdin=None, timeout=None):
    """Run a program built for `target` and return a `subprocess.CompletedProcess` with byte outputs; a death by
    signal N has returncode -N on both routes. A target that is not Linux runs on the host. `env`: variables of the
    program in addition to its usual environment. Raises NoLinuxRunner when a Linux program cannot run here."""
    env = dict(env or {})
    runner = linux_runner() if is_linux_target(target) else None
    if runner is None:
        cmd, full = [str(path)] + list(args), dict(os.environ, **env) if env else None
    else:
        cmd, full, token = runner.command(path, args, env, timeout)
    r = subprocess.run(cmd, cwd=None if cwd is None else str(cwd), env=full, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=timeout, **({"input": stdin} if stdin is not None
                                                                    else {"stdin": subprocess.DEVNULL}))
    if runner is not None:
        rc, err, failure = runner.decode(token, r.returncode, r.stderr)
        if failure:
            raise OSError("cannot execute %s: %s" % (path, failure))
        r.returncode, r.stderr = rc, err
    return r


# ----------------------------------------------------------------------------------------------
# Child processes
# ----------------------------------------------------------------------------------------------

def restore_child_status():
    """POSIX: a parent that ignores SIGCHLD hands that on through exec; the kernel then reaps the children itself and
    Python reports exit status 0 for every one of them."""
    if not WINDOWS:
        try:
            signal.signal(signal.SIGCHLD, signal.SIG_DFL)
        except ValueError:          # not the main thread
            pass


restore_child_status()


if WINDOWS:
    Popen = subprocess.Popen
else:
    class Popen(subprocess.Popen):
        """subprocess.Popen that keeps the resource usage of the child (`os.wait4`)."""

        rusage = None

        def _try_wait(self, wait_flags):
            try:
                pid, sts, usage = os.wait4(self.pid, wait_flags)
            except ChildProcessError:
                return self.pid, signal.SIGKILL          # the status is lost: never report success
            if pid == self.pid:
                self.rusage = usage
            return pid, sts


def peak_bytes(proc):
    """Peak memory in bytes of a finished child started with `hostenv.Popen` (0: unknown). Windows:
    max(PeakWorkingSetSize, PeakPagefileUsage), ADR-0064 D1. Linux: ru_maxrss, which can include the memory of the
    starting process before `exec`, so it is a floor of about the size of the tool itself."""
    try:
        if WINDOWS:
            if not hasattr(proc, "_handle"):
                return 0
            import bootstrap
            return bootstrap.peak_rss_bytes(int(proc._handle))
        usage = getattr(proc, "rusage", None)
        return 0 if usage is None else usage.ru_maxrss * 1024
    except Exception:
        return 0


_PY_SHIM = None
_PY_SHIM_LOCK = threading.Lock()


def python_path_env(env):
    """Make `python` started by a test oracle mean the running interpreter (Ubuntu has only `python3`). Changes `env`
    in place. Nothing to do on Windows: CreateProcess looks next to the parent interpreter first."""
    global _PY_SHIM
    if WINDOWS:
        return env
    with _PY_SHIM_LOCK:
        if _PY_SHIM is None:
            d = tempfile.mkdtemp(prefix="axiom-python-")
            atexit.register(shutil.rmtree, d, True)
            for name in ("python", "python3"):
                p = os.path.join(d, name)
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write("#!/bin/sh\nexec %s \"$@\"\n" % shlex.quote(sys.executable))
                os.chmod(p, 0o755)
            _PY_SHIM = d
    path = env.get("PATH") or os.defpath
    if path.split(os.pathsep)[0] != _PY_SHIM:
        env["PATH"] = _PY_SHIM + os.pathsep + path
    return env
