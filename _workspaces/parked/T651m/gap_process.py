import sys
p = sys.argv[1]
s = open(p, newline="").read()
def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new)

sub('''    let mut wname: [256]u16 = [0u16; 256];''',
    '''    // A name that does not fit would be cut and read another variable.
    if name_len > 254 {
        return -4;
    }
    let mut wname: [256]u16 = [0u16; 256];''')
sub('''    let wlen = GetModuleFileNameW(0 as *mut u8, wbuf, 2048);
    if wlen == 0 {''', '''    // A result equal to the size is a cut path.
    let wlen = GetModuleFileNameW(0 as *mut u8, wbuf, 2048);
    if wlen == 0 || wlen >= 2048u32 {''')
open(p, "w", newline="").write(s)
