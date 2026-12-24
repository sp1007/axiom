# T651m report — a long Windows path is an error, not another file

## Summary

`std/sys/windows/io.ax` and `iocp.ax` now use the conversion of `std/sys/windows/fs.ax` instead of their own cutting loops.
The conversion is now `pub` and strict (G1, in `fs.ax`), the variable name and the executable path are no longer cut
(G2, `process.ax`), console writes above 512 UTF-16 units no longer panic, and `tests/selfhost/bundle_common.py` has the
one line the self-build needs (G3). Fixed point OK; gate and the rest of `tests/std`: two failures, both passing when run
alone (see "Round after T651e"). The sections before that round describe the state while `fs.ax` and `process.ax` were
still held by T651e.

Scratch directory below: `S=C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T651m`.

## The fault at HEAD

`fs.write` / `write_string` / `File.create` with a path of 1023 units empties the file of the first 1022 units. Only `\\?\`
paths get that far (other paths above 259 units are already refused by Win32). `tests/std/long_paths` against HEAD `std`
(`python tests/std/long_paths/long_paths.py $S/bin/axc.exe $S/headroot $S/t-head`), -O0 and -O1 alike:

- `ascii`, `vietnamese`, `pair_at_cut`, `after_pair`: content `b''` instead of `b'keep'`; every operation reports `Ok`
- `absent`: a file `victim_abc` is created
- raw bytes: files `n`, `nÀ`, `nø`, lone surrogates and U+FFFD names are created, and `n` is emptied

## The shared conversion

Checked `utf8_to_wpath` as it is at HEAD:

| Input | Behaviour | Right? |
|---|---|---|
| does not fit, or a NUL byte | empty result | yes |
| continuation bytes | not checked: `n C3 00` swallows the NUL | no |
| overlong forms | accepted: `n C0 80 x` becomes `n` + NUL unit + `x`, so **`n` is opened and emptied** | no, data loss |
| surrogates `ED A0 80`, above U+10FFFF, bad or truncated lead | accepted or U+FFFD | no |
| surrogate pair at the end | `out_pos + 2 < cap` leaves room for both units | yes |

With `pub` alone and the new `io.ax`/`iocp.ax`, the test still fails in 32 lines and `n` is still emptied, so G1 needs both.

A limit detail, unchanged: a path of 1022 units is accepted, and one of 1023 units is accepted if it ends in a surrogate pair.
Neither is cut.

## Path gap G1 (required): `std/sys/windows/fs.ax`

Applies to HEAD and to T651e's version (T651e does not touch this function). Script form: `python $S/gap.py <fs.ax>`.
Replace `unsafe fn utf8_to_wpath` from its signature down to (not including) `if cp <= 0xFFFF {` with:

```
// UTF-8 to NUL-terminated UTF-16 for a path. A text that would name something else (it does not fit in `cap` units,
// holds a NUL or is not UTF-8) converts to the empty string; the result is the number of units.
pub unsafe fn utf8_to_wpath(path: *const u8, path_len: usize, wpath: *mut u16, cap: usize) -> usize {
    let mut in_pos: usize = 0;
    let mut out_pos: usize = 0;
    while in_pos < path_len && out_pos + 2 < cap {
        let b0 = *(path + in_pos) as u32;
        let mut cp: u32 = b0;
        let mut step: usize = 1;
        // The smallest code point of this length: less is an overlong form or, for one byte, NUL.
        let mut least: u32 = 1;
        if b0 >= 0x80 {
            if (b0 & 0xE0) == 0xC0 {
                cp = b0 & 0x1F;
                step = 2;
                least = 0x80;
            } else if (b0 & 0xF0) == 0xE0 {
                cp = b0 & 0x0F;
                step = 3;
                least = 0x800;
            } else if (b0 & 0xF8) == 0xF0 {
                cp = b0 & 0x07;
                step = 4;
                least = 0x10000;
            } else {
                break;
            }
            if step > path_len - in_pos {
                break;
            }
            let mut i: usize = 1;
            while i < step && (*(path + in_pos + i) & 0xC0u8) == 0x80u8 {
                cp = (cp << 6) | (*(path + in_pos + i) as u32 & 0x3F);
                i = i + 1;
            }
            if i < step {
                break;
            }
        }
        if cp < least || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF) {
            break;
        }
        in_pos = in_pos + step;

```

## Path gap G2 (recommended): `std/sys/windows/process.ax`, after T651e

- `__ax_host_env_get` cuts a name at 254-255 units and returns **another variable's value** (shown: a 300-byte name read the
  value of the 254-byte variable; `python $S/env.py`).
- `__ax_host_exe_path` returns a cut path if `GetModuleFileNameW` fills the 2048 units (not reproduced).

```
 pub unsafe fn __ax_host_env_get(name: *const u8, name_len: usize, buf: *mut u8, cap: usize) -> i64 {
+    // A name that does not fit would be cut and read another variable.
+    if name_len > 254 {
+        return -4;
+    }
     let mut wname: [256]u16 = [0u16; 256];
 ...
+    // A result equal to the size is a cut path.
     let wlen = GetModuleFileNameW(0 as *mut u8, wbuf, 2048);
-    if wlen == 0 {
+    if wlen == 0 || wlen >= 2048u32 {
```

With G2 the demonstration returns an error, and T651e's `host_services.py ... windows` passes. A heap buffer for the name
would also work functionally, but it makes that test fail (see Follow-ups 1), so the smaller change is proposed.

`process_run_self` and the argument functions have no cut buffer. `std/sys/windows` has no library loading.

## G3 (required): `tests/selfhost/bundle_common.py`

One line in the loop over `STD_SYS_WINDOWS_FILES`: `src = src.replace("use std.sys.windows.", "use host_sys_")`.
I first called it optional; that was wrong. The compiler's own bundle kept the `use` in `host_sys_io`, and **stage 1 of the
self-build failed** (`AX_NAME_UNRESOLVED_IMPORT`). The bundle check that passed (`qa_kernel_arena`) had resolved it from the
disk `std`, which the bootstrap does not do.

Checked: the only `use std.sys.windows.` line in the bundled files is `io.ax`'s import of `fs`, which the bundle defines
(`os.ax` has no import, `self_process.ax` is not bundled and only names modules in a comment); no string or comment matches
the pattern; the loop handles Windows files only, so the Linux providers are unaffected. `gen_interp_opt_tests.py` has its
own file list but no other use of the helper's replacement. `gen_selfhost_bundles.py --force` and then `--check`: 47
generators, 163 files, no difference.

## Linux (`std/sys/linux`)

No cut. `sys_c_path` refuses `source_len >= capacity`, a NUL and non-UTF-8. Arguments and environment are read from the stack.
`readlinkat` on `/proc/self/exe` fails with ENAMETOOLONG in the kernel before it could fill 4096 bytes (from kernel behaviour,
not run). The 8192-byte read of `/proc/self/status` holds no path, name or argument.

## Size and linking (import of `fs.ax` into `std.io`)

`$S/size/{hello,open}.ax`, HEAD std against the change with G1, bytes:

| program | -O0 | -O1 |
|---|---|---|
| hello | 34816 -> 34816 | 19968 -> 19968 |
| `write_string` | 76288 -> 73216 | 41984 -> 39936 |

A program that defines its own `__ax_host_remove` and uses `std.io` still links and calls its own.

## Console output (follow-up 2 of the first draft, fixed here)

**At HEAD:** `print`/`eprint` of more than 512 UTF-16 units (511 letters and the newline still work) to a real console
panics with `index out of bounds`, exit 101 (`wbuf` in `__ax_host_write` is bounds-checked, so no memory is overrun). Pipes
and files are not affected. Callers with long buffers: `print`, `eprint` (whole string), and the compiler's own output
writes (`compiler/driver/opts.ax`, `pipeline.ax`; from reading, not run).

**Now** (`write_console` in `io.ax`): pieces of at most 512 units that never split a code point or a surrogate pair; after
a short `WriteConsoleW` the rest of the piece is written; if it fails or takes nothing, the result is the bytes of the whole
pieces already written, or -9 if there are none (part of the failing piece may be on screen already, and a caller that
retries shows it again). The failure and short-write branches are not tested: a real console cannot be made to do either.
`print` and `eprint` ignore the result, as before.

**Cut UTF-8 is not put together across calls.** Each byte of a sequence that is cut at the end of one write, and each
byte of its rest in the next, shows as U+FFFD (from reading). Keeping up to three bytes per handle needs state, a flush at
exit and an order between threads, and returning a short count does not help (the caller would send the incomplete tail
alone). `print` passes whole strings, so only a byte-wise writer to the console can meet this. Continuation bytes are now
checked: a bad one shows U+FFFD and the next byte is read again.

**Test:** `console_write_windows.test` (`console_write.py`; it lies in `tests/std/long_paths`, the only test directory of
this task). It allocates a console, runs -O0 and -O1 and reads the screen: 511, 512, 513 and 5000 units, Vietnamese text, an
emoji across the piece border, one ending a piece, and 1200 units of pairs. The screen returns a pair as one U+FFFD, so a
split pair would show as two. It passed 4 times in a row with G1; HEAD fails with the panic. The interpreter is not covered.

## Tests

`tests/std/long_paths/long_paths_windows.test` (Windows only, exec manifest): MIR interpreter, -O0, -O1; exact stdout (137 lines) and the files on disk.

- above the limit: ASCII, Vietnamese, a surrogate pair at the cut, a character after a pair, and no file present; open, create,
  append, `write_string`, `read_to_string`, `fs.write`, `fs.read`, and async open/create/open_append/open_rw
- at the limit: the same operations work (1022 units; 1023 with a pair at the end)
- bytes: NUL, overlong NUL and slash, NUL as continuation, truncated, bad continuation, surrogate, above U+10FFFF, bad lead

All directories are made under a fresh temporary directory of the test.

## Round after T651e (HEAD bfabde0b)

G1 and G2 are applied to HEAD's `fs.ax` and `process.ax` (the Summary and the gap sections above describe the state
before that). `compiler/` in the snapshot equals HEAD (`git diff --stat HEAD -- compiler std` there lists only the four
`std/sys/windows` files).

**`self_process.ax` and `os.ax` need no change.** `process_run_self` refuses a name or value above 32766 bytes and sizes its
heap buffers from the lengths; the executable path is checked against 32767; the command line and the saved variables are
copied whole. No cut there. (`wide_text` turns a malformed name or value into U+FFFD, a substitution rather than a cut.)

**G2 test:** `tests/std/long_paths/env_name.ax`: 254 bytes -> -1 (unset), 255 and 300 -> -4. The limit counts bytes, so a
non-ASCII name of 255 bytes or more is refused although it might fit 255 units.

**Memory** (`memgate --only b2_json_fmt_O1`, the HEAD compiler from the cache): arenas 13962605 with HEAD std, 13860337
with the new std; heap_peak 26031920 -> 25885080. The change costs nothing.

**Build** (snapshot, shared lock): `python tools/build_axiomc.py` -> `FIXED-POINT (O1) OK`, axiomc2 sha256
`3be7d254...6e42`.

**Own tests** (`python tools/axtest.py tests/std/long_paths --compiler build/axiomc2.exe -j 2 --no-cache`): 5 of 5 pass,
so `long_paths` now passes in the interpreter too.

**Task gate:** `python tools/taskgate.py --task T651m --compiler build/axiomc2.exe -j 2`: 608 ids, 5766 s,
`TOTAL 1362 PASS 1361 FAIL 1 SKIP 0 XFAIL 0` (**exit 1**). WEAK-NATIVE 1 in the run, 0 in the task's tests.
archcheck clean (290 files, 0 violations), smoke-check OK, memgate PASS (b2_json_fmt_O1: arenas 13.23 MiB -0.7 %,
heap_peak 24.69 MiB +0.5 %, rss 39.0 MB; nothing raised).

The one failure is `std/fs_links/qa_paths_linux.test` (4.5 s; not mine, links `std/sys/linux` only):
`FileNotFoundError: ''` in its Linux half, meaning `wsl.exe --exec wslpath -a` returned an empty string with exit code 0
(`fs_links.py:wsl_path`). Run alone on the same snapshot and compiler it passes
(`python tools/axtest.py tests/std/fs_links/qa_paths_linux.test --compiler build/axiomc2.exe --no-cache`:
`TOTAL 1 PASS 1`, 7m47s). I read it as a WSL flake; `wsl_path` could refuse an empty answer and retry.

**Rest of tests/std** (206 ids the gate did not select): `python tools/axtest.py --id-file std_rest.txt --compiler
build/axiomc2.exe -j 2`: `TOTAL 481 PASS 480 FAIL 1`, WEAK-NATIVE 0. The failure was a time limit:
`std/float_fmt/qa_adv.ax [interp]` did not finish within its 900 s under load. Run alone
(`python tools/axtest.py tests/std/float_fmt/qa_adv.ax --compiler build/axiomc2.exe --no-cache`) all three modes pass
(`TOTAL 3 PASS 3`). It opens no file and was not slowed by this change as far as its imports show (`std.text.fmt.float`,
no `std.sys.windows`), but I did not time it against HEAD.

## Follow-ups

1. Axiom PE images have no `.pdata`/`.xdata`. After an access violation the exit code depends on stack residue: the same
   crash child of `tests/std/host_services` exits `0xC0000005` or `0xC0000409` (under gdb: same faulting instruction and
   `rsp`). That test expects `0xC0000005` and is fragile.
2. The interpreter's asynchronous files differ from the native ones, on any path length: after create + write at 0,
   `open_rw` + write at 2 and `open_append` + write at 4, the native file is `+a+a+a`, the interpreter's `\0\0\0\0+a`
   (`$S/ip/a.ax`). The test therefore writes through one handle only and merely opens the other two.
3. Longer paths: a `\\?\` prefix with a heap buffer of 32767 units in the one conversion would lift the limit. Not cheap
   enough here (every caller has its own stack buffer).

## Files changed

- std/sys/windows/io.ax
- std/sys/windows/iocp.ax
- std/sys/windows/fs.ax
- std/sys/windows/process.ax
- tests/std/long_paths/long_paths.ax.in
- tests/std/long_paths/long_paths.py
- tests/std/long_paths/long_paths_windows.test
- tests/std/long_paths/console_write.py
- tests/std/long_paths/console_write_windows.test
- tests/std/long_paths/env_name.ax
- tests/selfhost/bundle_common.py
- _workspaces/reports/T651m-report.md

STATUS: COMPLETE round=0
