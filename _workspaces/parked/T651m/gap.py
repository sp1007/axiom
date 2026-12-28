# Applies the std/sys/windows/fs.ax path gap of T651m to the file given.
import sys
p = sys.argv[1]
s = open(p, newline="").read()
a = s.index("unsafe fn utf8_to_wpath(")
b = s.index("        if cp <= 0xFFFF {", a)
new = '''// UTF-8 to NUL-terminated UTF-16 for a path. A text that would name something else (it does not fit in `cap` units,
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

'''
s = s[:a] + new + s[b:]
open(p, "w", newline="").write(s)
