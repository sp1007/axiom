"""QA (T066 round 3): random structs of 1 to 24 bytes, most of them `@repr(packed)`, nested and with arrays, against clang.

Every struct goes both ways by name and by pointer, with 0 to 7 integers and 0 to 8 floats in front of it. The expected values are
literals on both sides. Guards, array neighbours and values at the end of a mapped page show accesses past the struct.
Longer campaign: qa_packed_fuzz.py <compiler> <root> <tmp> <first seed> <seeds> <structs> <clang flags...>
"""
import os
import random
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_sysv_edge as q  # noqa: E402

# Axiom type: C type, size
SC = {'i8': ('int8_t', 1), 'u8': ('uint8_t', 1), 'i16': ('int16_t', 2), 'u16': ('uint16_t', 2), 'i32': ('int32_t', 4), 'u32': ('uint32_t', 4),
      'i64': ('int64_t', 8), 'u64': ('uint64_t', 8), 'f32': ('float', 4), 'f64': ('double', 8), 'f16': ('_Float16', 2), 'bool': ('_Bool', 1)}


def gen(seed, N):
    R = random.Random(seed); S = []  # (packed, fields, size, align)
    def sz(f): return (SC[f[1]][1],) * 2 if f[0] == 'sc' else (S[f[1]][2], S[f[1]][3]) if f[0] == 'st' else (sz(f[1])[0] * f[2], sz(f[1])[1])
    def layout(p, fs):
        o = 0; al = 1
        for f in fs:
            s, a = sz(f)
            if not p: o = (o + a - 1) // a * a; al = max(al, a)
            o += s
        return (o + al - 1) // al * al, al
    while len(S) < N:
        lim = R.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 16, 16, 20, 24]); fs = []; p = R.random() < .75
        for _ in range(40):
            r = R.random()
            f = ('st', R.randrange(len(S))) if S and r < .25 else ('sc', R.choice(list(SC)))
            if R.random() < .2: f = ('ar', f, R.randint(1, 4))
            if layout(p, fs + [f])[0] <= lim: fs.append(f)
        if fs: S.append((p, fs, *layout(p, fs)))
    def val(t):
        if t == 'bool': return R.choice([True, False])
        if t[0] == 'f': return R.randint(-500, 500) / 4
        b = int(t[1:]); return R.randint(-(2 ** (b - 1)) + 1, 2 ** (b - 1) - 1) if t[0] == 'i' else R.randint(0, 2 ** b - 1)
    def tv(f): return val(f[1]) if f[0] == 'sc' else [tv(f[1]) for _ in range(f[2])] if f[0] == 'ar' else [tv(x) for x in S[f[1]][1]]
    def lit(t, v, ax):
        if t == 'bool': return str(v).lower() if ax else str(int(v))
        if t == 'f16': return '((%rf32) as f16)' % v if ax else '(_Float16)%rf' % v
        if t[0] == 'f': return (repr(v) + ('f32' if t == 'f32' else '')) if ax else repr(v) + ('f' if t == 'f32' else '')
        return str(v) + t if ax else '(%s)%d%s' % (SC[t][0], v, 'ULL' if t[0] == 'u' else 'LL')
    def show(f, v, ax):
        if f[0] == 'sc': return lit(f[1], v, ax)
        if f[0] == 'ar': return ('[%s]' if ax else '{%s}') % ', '.join(show(f[1], x, ax) for x in v)
        s = ', '.join(('f%d: ' % i if ax else '') + show(g, x, ax) for i, (g, x) in enumerate(zip(S[f[1]][1], v)))
        return 'S%d { %s }' % (f[1], s) if ax else '{%s}' % s
    def leaves(f, v, p):
        if f[0] == 'sc': yield p, f[1], v
        elif f[0] == 'ar':
            for i, x in enumerate(v): yield from leaves(f[1], x, '%s[%d]' % (p, i))
        else:
            for i, (g, x) in enumerate(zip(S[f[1]][1], v)): yield from leaves(g, x, '%s.f%d' % (p, i))
    def chk(k, v, p, ax, bad):
        o = []
        for i, (q, t, x) in enumerate(leaves(('st', k), v, p)):
            if ax: o.append('let q%d = %s; if %s { %s }' % (i, q, ('(q%d as f32) != (%rf32)' % (i, x)) if t == 'f16' else 'q%d != %s' % (i, lit(t, x, 1)), bad))
            else: o.append('if (%s != %s) %s;' % (('(float)' if t == 'f16' else '') + q, '%rf' % x if t == 'f16' else lit(t, x, 0), bad))
        return ' '.join(o)
    def td(f, ax):
        if f[0] == 'ar': return '[%d]%s' % (f[2], td(f[1], ax))
        return 'S%d' % f[1] if f[0] == 'st' else f[1] if ax else SC[f[1]][0]
    C = ['''#include <stdint.h>
typedef int64_t L; extern void c_fail(L);
static L sys6(L n,L a,L b,L c,L d,L e,L f){L r;register L r10 __asm__("r10")=d;register L r8 __asm__("r8")=e;register L r9 __asm__("r9")=f;
__asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c),"r"(r10),"r"(r8),"r"(r9):"rcx","r11","memory");return r;}
static char*page_end(void){char*p=(char*)sys6(9,0,8192,3,0x22,-1,0);for(int i=0;i<4096;i++)((volatile char*)p)[i]=0x77;sys6(10,(L)p+4096,4096,0,0,0,0);return p+4096;}
static void same(const volatile char*p,int n,L k){for(int i=1;i<=64;i++)if(p[-i]!=0x77){c_fail(k);return;}}
void *memset(void*d,int c,uint64_t n){void*r=d;__asm__ volatile("rep stosb":"+D"(d),"+c"(n):"a"(c):"memory");return r;}
void *memcpy(void*d,const void*s,uint64_t n){void*r=d;__asm__ volatile("rep movsb":"+D"(d),"+S"(s),"+c"(n)::"memory");return r;}
static int nf; void c_fail(L x){ if(nf++>30) return; char b[24]; int i=24; b[--i]='\\n'; do{b[--i]='0'+x%10;x/=10;}while(x); sys6(1,1,(L)(b+i),24-i,0,0,0);} L c_nf(void){return nf;}
__attribute__((noinline)) void clob(void){__asm__ volatile("mov $-1,%%rax\\nmov %%rax,%%rcx\\nmov %%rax,%%rdx\\nmov %%rax,%%rsi\\nmov %%rax,%%rdi\\nmov %%rax,%%r8\\nmov %%rax,%%r9\\nmov %%rax,%%r10\\nmov %%rax,%%r11\\n'''
      + ''.join('pcmpeqd %%%%xmm%d,%%%%xmm%d\\n' % (i, i) for i in range(16)) + '":::"rax","rcx","rdx","rsi","rdi","r8","r9","r10","r11"' + ''.join(',"xmm%d"' % i for i in range(16)) + ');}\nL idl(L x){return x;}']
    A = ['module pkz']; ext = ['fn c_fail(x: i64);', 'fn c_nf() -> i64;', 'fn idl(x: i64) -> i64;', 'fn clob();']; body = []
    for k, (p, fs, size, al) in enumerate(S):
        def cf(i, f):
            d = ''
            while f[0] == 'ar': d += '[%d]' % f[2]; f = f[1]
            return '%s f%d%s;' % (td(f, 0), i, d)
        C.append('typedef struct %s{ %s } S%d; _Static_assert(sizeof(S%d)==%d,"");' % ('__attribute__((packed)) ' if p else '', ' '.join(cf(i, f) for i, f in enumerate(fs)), k, k, size))
        A += ['@derive(Copy)', '@repr(packed)' if p else '@repr(C)', 'struct S%d { %s }' % (k, ', '.join('f%d: %s' % (i, td(f, 1)) for i, f in enumerate(fs)))]
        A += ['@repr(packed) struct G%d { lo: u64, s: S%d, hi: u64 }' % (k, k)]
        T = ('st', k); v = tv(T); w = tv(T); ni = R.randint(0, 7); nf = R.choice([0, 1, 6, 7, 8]); n = k * 100
        cps = ''.join('L i%d, ' % i for i in range(ni)) + ''.join('double d%d, ' % i for i in range(nf)) + 'S%d s, L z, float y, S%d t' % (k, k)
        aps = ''.join('i%d: i64, ' % i for i in range(ni)) + ''.join('d%d: f64, ' % i for i in range(nf)) + 's: S%d, z: i64, y: f32, t: S%d' % (k, k)
        pre = ''.join('%d, ' % (i + 5) for i in range(ni)) + ''.join('%d.5, ' % (i + 5) for i in range(nf))
        cc = ' '.join('if(i%d!=%d) c_fail(%d);' % (i, i + 5, n + 1) for i in range(ni)) + ' '.join('if(d%d!=%d.5) c_fail(%d);' % (i, i + 5, n + 2) for i in range(nf)) + ' if(z!=77||y!=2.5f) c_fail(%d); ' % (n + 3)
        ac = ' '.join('if i%d != %d { unsafe { c_fail(%d); } }' % (i, i + 5, n + 4) for i in range(ni)) + ' ' + ' '.join('if d%d != %d.5 { unsafe { c_fail(%d); } }' % (i, i + 5, n + 5) for i in range(nf)) + ' if z != 77 || y != 2.5f32 { unsafe { c_fail(%d); } } ' % (n + 6)
        C.append('extern S%d ax%d(%s); static const S%d cv%d=%s, cw%d=%s;' % (k, k, cps, k, k, show(T, v, 0), k, show(T, w, 0)))
        C.append('__attribute__((noinline)) S%d cf%d(%s){ %s %s %s clob(); return cw%d; }' % (k, k, cps, cc, chk(k, v, 's', 0, 'c_fail(%d)' % (n + 7)), chk(k, w, 't', 0, 'c_fail(%d)' % (n + 8)), k))
        ty = '(%s)' % cps
        C.append('typedef S%d (*T%d)%s; T%d ptr%d(void){return cf%d;}' % (k, k, ty, k, k, k))
        C.append('S%d *edge%d(void){ S%d*p=(S%d*)page_end()-1; memcpy(p,&cv%d,sizeof*p); return p; } void echk%d(S%d*p){ same((char*)p,0,%d); }' % (k, k, k, k, k, k, k, n + 9))
        C.append('void drive%d(T%d f){ S%d*p=edge%d(); clob(); S%d r=ax%d(%s*p,77,2.5f,cw%d); %s *p=f(%s*p,77,2.5f,cw%d); %s echk%d(p); }' % (k, k, k, k, k, k, pre, k, chk(k, w, 'r', 0, 'c_fail(%d)' % (n + 10)), pre, k, chk(k, w, '(*p)', 0, 'c_fail(%d)' % (n + 11)), k))
        fty = 'extern "C" fn(%s) -> S%d' % (', '.join(['i64'] * ni + ['f64'] * nf + ['S%d' % k, 'i64', 'f32', 'S%d' % k]), k)
        ext += ['fn cf%d(%s) -> S%d;' % (k, aps, k), 'fn ptr%d() -> %s;' % (k, fty), 'fn edge%d() -> *mut S%d; fn echk%d(p: *mut S%d);' % (k, k, k, k), 'fn drive%d(f: %s);' % (k, fty)]
        A.append('@no_mangle pub extern "C" fn ax%d(%s) -> S%d { %s %s %s %s %s }' % (k, aps, k, 'unsafe { clob(); }' if k % 2 else '', ac, chk(k, v, 's', 1, 'unsafe { c_fail(%d); }' % (n + 12)), chk(k, w, 't', 1, 'unsafe { c_fail(%d); }' % (n + 13)), show(T, w, 1)))
        f = lambda e: 'unsafe { c_fail(%d); }' % (n + e)
        A.append('''fn t%d() { unsafe {
  let l0 = idl(3); let l1 = idl(4); let l2 = idl(5); let l3 = idl(6); let l4 = idl(7);
  let v = %s; let w = %s;
  let mut g = G%d { lo: 1311768467463790320u64, s: v, hi: 81985529216486895u64 };
  g.s = cf%d(%sg.s, 77, 2.5f32, w);
  let lo = g.lo; let hi = g.hi; if lo != 1311768467463790320u64 || hi != 81985529216486895u64 { c_fail(%d); }
  let gs = g.s; %s
  let mut a: [3]S%d = [v, v, v]; let h = ptr%d();
  a[1] = h(%sa[0], 77, 2.5f32, w); let a0 = a[0]; let a1 = a[1]; let a2 = a[2]; %s %s %s
  let p = edge%d(); *p = cf%d(%s*p, 77, 2.5f32, w); let pv = *p; %s echk%d(p);
  let q = edge%d(); *q = ax%d(%s*q, 77, 2.5f32, w); let qv = *q; %s echk%d(q);
  drive%d(ax%d); drive%d(ptr%d());
  if l0 + l1 * 2 + l2 * 3 + l3 * 4 + l4 * 5 != 85 { c_fail(%d); }
} }''' % (k, show(T, v, 1), show(T, w, 1), k, k, pre, n + 14, chk(k, w, 'gs', 1, f(15)), k, k, pre, chk(k, v, 'a0', 1, f(16)), chk(k, w, 'a1', 1, f(17)), chk(k, v, 'a2', 1, f(18)),
              k, k, pre, chk(k, w, 'pv', 1, f(19)), k, k, k, pre, chk(k, w, 'qv', 1, f(20)), k, k, k, k, k, n + 21))
        body.append('    t%d();' % k)
    A += ['extern "C" {'] + ['    ' + e for e in ext] + ['}', 'fn main() -> i32 {'] + body + ['    if unsafe { c_nf() } == 0 { 42 } else { 1 }', '}']
    ax = '\n'.join(A) + '\n'
    ax = re.sub(r'(c_fail\(\d+\); (?:\} )?\})', r'\1\n', ax).replace('unsafe { clob(); }', 'unsafe { clob(); }\n')
    return '\n'.join(C) + '\n', ax, S


def call(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "qa_packed_fuzz")
    os.makedirs(out, exist_ok=True)
    first, seeds, count = [int(a) for a in sys.argv[4:7]] or [66, 2, 45]
    flags = sys.argv[7:]
    bad = []
    for seed in range(first, first + seeds):
        base = os.path.join(out, "s%d" % seed)
        c, ax, _ = gen(seed, count)
        q.write(base + ".c", c)
        q.write(base + ".ax", ax)
        for copt in flags or ["-O0", "-O2"]:
            rc, text = call(["clang", "--target=x86_64-linux-gnu", "-c", "-w", copt, "-ffreestanding", "-fno-stack-protector", "-mf16c",
                             base + ".c", "-o", base + ".o"])
            if rc != 0:
                sys.stderr.write("FAIL: clang:\n%s\n" % text)
                sys.exit(1)
            for opt in ("-O0", "-O1"):
                what = "seed %d clang %s axiom %s" % (seed, copt, opt)
                rc, text = call([compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux", opt,
                                 base + ".ax", base + ".o", "-o", base + opt])
                if rc != 0:
                    bad.append("%s: build: %s" % (what, text[:500]))
                    continue
                rc, text = call((["wsl.exe", "--exec"] if os.name == "nt" else []) + [q.to_wsl(base + opt)])
                if rc != 42:
                    # A number is 100 * struct + check; see `gen`.
                    bad.append("%s: exit %d, checks %s" % (what, rc, text.split()[:20]))
    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS qa_packed_fuzz")


if __name__ == "__main__":
    main()
