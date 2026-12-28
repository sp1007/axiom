"""QA (T066 round 1): random C signatures, clang against the compiler under test, at -O0 and -O1.

Each case is one signature of 0 to 11 parameters over scalars and nested `@repr(C)` structs with a random return type.
It is called from Axiom to C (directly and through a pointer) and from C to Axiom (by name and through a pointer).
Both sides compare every leaf with the generated literal; C clobbers all caller-saved registers while integer and
float values stay live in the Axiom caller and in its recursive callers. Exit 42 = no mismatch.
"""
import os
import random
import subprocess
import sys

SC={'i8':('int8_t',1),'u8':('uint8_t',1),'i16':('int16_t',2),'u16':('uint16_t',2),'i32':('int32_t',4),'u32':('uint32_t',4),'i64':('int64_t',8),'u64':('uint64_t',8),'f32':('float',4),'f64':('double',8),'bool':('_Bool',1)}


def generate(seed, N, maxsz):
    rnd=random.Random(seed)
    structs=[]
    def scalar():
        return rnd.choice(['i8','u8','i16','u16','i32','u32','i64','u64','f32','f32','f64','f64','bool'])
    def mk():
        n=rnd.randint(1,maxsz); fs=[]
        for i in range(n):
            r=rnd.random()
            if r<.12 and structs: fs.append(('st',rnd.randrange(len(structs))))
            elif r<.25: fs.append(('ar',scalar(),rnd.randint(1,4)))
            else: fs.append(('sc',scalar()))
        structs.append(fs); return len(structs)-1
    for _ in range(max(12,N//3)): mk()
    def val(t):
        if t=='bool': return rnd.choice([True,False])
        if t[0]=='f': return rnd.randint(-4000,4000)/4
        b=int(t[1:]); 
        return rnd.randint(-(2**(b-1))+1,2**(b-1)-1) if t[0]=='i' else rnd.randint(0,2**b-1)
    def lit(t,v,ax):
        if t=='bool': return ('true' if v else 'false') if ax else str(int(v))
        if t[0]=='f': return (repr(v)+(t if t=='f32' else '')) if ax else repr(v)+('f' if t=='f32' else '')
        if ax: return str(v)+t
        return '((%s)%d%s)'%(SC[t][0],v,'ULL' if t[0]=='u' else 'LL')
    def tval(ty):
        if ty[0]=='sc': return val(ty[1])
        if ty[0]=='ar': return [val(ty[1]) for _ in range(ty[2])]
        return [tval(f) for f in structs[ty[1]]]
    def show(ty,v,ax):
        if ty[0]=='sc': return lit(ty[1],v,ax)
        if ty[0]=='ar':
            s=', '.join(lit(ty[1],x,ax) for x in v); return '['+s+']' if ax else '{'+s+'}'
        fs=structs[ty[1]]
        if ax: return 'S%d { '%ty[1]+', '.join('f%d: %s'%(i,show(f,x,1)) for i,(f,x) in enumerate(zip(fs,v)))+' }'
        return '(S%d){'%ty[1]+', '.join(show(f,x,0) for f,x in zip(fs,v))+'}'
    def leaves(ty,v,p):
        if ty[0]=='sc': yield p,ty[1],v
        elif ty[0]=='ar':
            for i,x in enumerate(v): yield '%s[%d]'%(p,i),ty[1],x
        else:
            for i,(f,x) in enumerate(zip(structs[ty[1]],v)): yield from leaves(f,x,'%s.f%d'%(p,i))
    def tn(ty,ax): return (ty[1] if ax else SC[ty[1]][0]) if ty[0]=='sc' else 'S%d'%ty[1]
    C=['#include <stdint.h>','extern void c_fail(int64_t);','void c_clob(void){__asm__ volatile("mov $-1,%%rax\\nmov %%rax,%%rcx\\nmov %%rax,%%rdx\\nmov %%rax,%%rsi\\nmov %%rax,%%rdi\\nmov %%rax,%%r8\\nmov %%rax,%%r9\\nmov %%rax,%%r10\\nmov %%rax,%%r11\\n'+''.join('pcmpeqd %%%%xmm%d,%%%%xmm%d\\n'%(i,i) for i in range(16))+'":::"rax","rcx","rdx","rsi","rdi","r8","r9","r10","r11"'+''.join(',"xmm%d"'%i for i in range(16))+');}']
    A=['module fz','']
    for i,fs in enumerate(structs):
        C.append('typedef struct { '+' '.join(('%s f%d;'%(SC[f[1]][0],j)) if f[0]=='sc' else ('%s f%d[%d];'%(SC[f[1]][0],j,f[2])) if f[0]=='ar' else 'S%d f%d;'%(f[1],j) for j,f in enumerate(fs))+' } S%d;'%i)
        A+=['@repr(C)','struct S%d { '%i+', '.join('f%d: %s'%(j,f[1] if f[0]=='sc' else '[%d]%s'%(f[2],f[1]) if f[0]=='ar' else 'S%d'%f[1]) for j,f in enumerate(fs))+' }']
    cases=[]
    def rty(): return ('sc',scalar()) if rnd.random()<.5 else ('st',rnd.randrange(len(structs)))
    for k in range(N):
        ps=[rty() for _ in range(rnd.randint(0,11))]; r=rty(); cases.append((ps,[tval(p) for p in ps],r,tval(r)))
    C.append('int64_t c_id(int64_t x){return x;}\ndouble c_idf(double x){return x;}')
    ext=['fn c_fail(x: i64);','fn c_clob();','fn c_id(x: i64) -> i64;','fn c_idf(x: f64) -> f64;']; main=[]; defs=[]; plains=[]
    for k,(ps,vs,r,rv) in enumerate(cases):
        cp=', '.join('%s p%d'%(tn(p,0),i) for i,p in enumerate(ps)) or 'void'
        ap=', '.join('p%d: %s'%(i,tn(p,1)) for i,p in enumerate(ps))
        C.append('__attribute__((noinline)) %s c_f%d(%s){'%(tn(r,0),k,cp)+' '.join('if(%s != %s) c_fail(%d);'%(q,lit(t,x,0),k*1000+j) for j,(q,t,x) in enumerate(l for i,p in enumerate(ps) for l in leaves(p,vs[i],'p%d'%i)))+' c_clob(); return %s; }'%show(r,rv,0))
        C.append('extern %s ax_f%d(%s);'%(tn(r,0),k,cp))
        C.append('typedef %s (*T%d)(%s); T%d c_ptr%d(void){return c_f%d;}'%(tn(r,0),k,cp,k,k,k))
        ca=', '.join(show(p,v,0) for p,v in zip(ps,vs))
        chk=lambda e,b:' '.join('if(%s != %s) c_fail(%d);'%(q,lit(t,x,0),k*1000+b+j) for j,(q,t,x) in enumerate(leaves(r,rv,e)))
        C.append('void c_drive%d(T%d f){ %s a=ax_f%d(%s); %s %s b=f(%s); %s }'%(k,k,tn(r,0),k,ca,chk('a',500),tn(r,0),ca,chk('b',600)))
        ty='extern "C" fn(%s) -> %s'%(', '.join(tn(p,1) for p in ps),tn(r,1))
        ext+=['fn c_f%d(%s) -> %s;'%(k,ap,tn(r,1)),'fn c_drive%d(f: %s);'%(k,ty),'fn c_ptr%d() -> %s;'%(k,ty)]
        defs+=['@no_mangle','pub extern "C" fn ax_f%d(%s) -> %s {'%(k,ap,tn(r,1))]
        if k%2: defs.append('    unsafe { c_clob(); }')
        for j,(q,t,x) in enumerate(l for i,p in enumerate(ps) for l in leaves(p,vs[i],'p%d'%i)):
            defs.append('    if %s != %s { unsafe { c_fail(%d) }; }'%(q,lit(t,x,1),k*1000+300+j))
        defs+=['    '+show(r,rv,1),'}']
        aa=', '.join(show(p,v,1) for p,v in zip(ps,vs))
        def achk(e,b): return ['        if %s != %s { c_fail(%d); }'%(q,lit(t,x,1),k*1000+b+j) for j,(q,t,x) in enumerate(leaves(r,rv,e))]
        plains+=['fn t%d(n: i64) -> i64 {'%k,'    if n > 0 { return t%d(n - 1) + 1; }'%k,'    unsafe {']
        plains+=['        let i%d = c_id(%d);'%(z,z+7) for z in range(6)]+['        let d%d = c_idf(%d.5);'%(z,z+7) for z in range(8)]
        plains+=['        let a = c_f%d(%s);'%(k,aa)]+achk('a',0+700)
        plains+=['        let g = c_ptr%d();'%k,'        let b = g(%s);'%aa]+achk('b',800)
        plains+=['        c_f%d(%s);'%(k,aa),'        c_drive%d(ax_f%d);'%(k,k)]
        plains+=['        if '+' + '.join('i%d * %d'%(z,z+1) for z in range(6))+' != %d { c_fail(%d); }'%(sum((z+7)*(z+1) for z in range(6)),k*1000+900)]
        plains+=['        if '+' + '.join('d%d * %d.0'%(z,z+1) for z in range(8))+' != %s { c_fail(%d); }'%(repr(sum((z+7.5)*(z+1) for z in range(8))),k*1000+901)]
        plains+=['    }','    0','}']
        main+=['    let x%d = unsafe { c_id(%d) };'%(k,k),'    if t%d(2) != 2 { unsafe { c_fail(%d) }; }'%(k,k*1000+902),'    if x%d != %d { unsafe { c_fail(%d) }; }'%(k,k,k*1000+903)]
    C.append('''static long sys(long n,long a,long b,long c){long r;__asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c):"rcx","r11","memory");return r;}
    void *memset(void*d,int c,unsigned long n){__asm__ volatile("rep stosb":"+D"(d),"+c"(n):"a"(c):"memory");return d;} static int nf; void c_fail(int64_t x){ if(nf++>40) return; char b[24]; int i=24; b[--i]='\\n'; do{b[--i]='0'+x%10;x/=10;}while(x); sys(1,1,(long)(b+i),24-i);} int64_t c_nf(void){return nf;}''')
    ext.append('fn c_nf() -> i64;')
    A+=['extern "C" {']+['    '+e for e in ext]+['}']+defs+plains+['fn main() -> i32 {']+main+['    if unsafe { c_nf() } == 0 { 42 } else { 1 }','}']
    return '\n'.join(C) + '\n', '\n'.join(A) + '\n'


def run(argv):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main():
    compiler, root, tmp = (os.path.abspath(a) for a in sys.argv[1:4])
    bad = []
    for seed, cases, max_fields, copt in ((2, 25, 5, "-O1"), (20, 25, 9, "-O1"), (22, 25, 2, "-O0"), (41, 40, 6, "-O2")):
        d = os.path.join(tmp, "qa_sysv_fuzz_%d" % seed)
        os.makedirs(d, exist_ok=True)
        c_text, ax_text = generate(seed, cases, max_fields)
        for name, text in (("c.c", c_text), ("a.ax", ax_text)):
            with open(os.path.join(d, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        obj = os.path.join(d, "c.o")
        r = run(["clang", "--target=x86_64-linux-gnu", "-c", copt, "-ffreestanding", "-fno-stack-protector", "-w",
                 os.path.join(d, "c.c"), "-o", obj])
        if r.returncode != 0:
            sys.stderr.write("FAIL: clang:\n%s\n" % r.stdout.decode("utf-8", "replace")[:2000])
            sys.exit(1)
        for opt in ("-O0", "-O1"):
            exe = os.path.join(d, "x" + opt)
            r = run([compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux", opt,
                     os.path.join(d, "a.ax"), obj, "-o", exe])
            if r.returncode != 0:
                bad.append("seed %d %s: build: %s" % (seed, opt, r.stdout.decode("utf-8", "replace")[:600]))
                continue
            p = exe.replace("\\", "/")
            argv = ["wsl.exe", "--exec", "/mnt/" + p[0].lower() + p[2:]] if os.name == "nt" else [exe]
            w = run(argv)
            if w.returncode != 42:
                bad.append("seed %d %s: exit %d, failing checks %r" % (seed, opt, w.returncode, w.stdout[:200]))
    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS qa_sysv_fuzz")


if __name__ == "__main__":
    main()
