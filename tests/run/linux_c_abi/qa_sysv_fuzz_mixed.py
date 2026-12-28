"""QA (T066 round 2): random C signatures that mix every argument class, clang against the compiler under test.

`qa_sysv_fuzz` covers scalars and small structs. Here `i128`, `f16`, `str`, 128-bit and 256-bit vectors, structs that hold
them and structs of about 4096 bytes and more compete for the registers. Each signature is called from Axiom to C, from C
to Axiom and from Axiom to Axiom, by name and through a pointer. Both sides compare every leaf with the generated literal
while integers and floats stay live in the callers. Exit 42 = no mismatch.
"""
import os
import random
import subprocess
import sys

SC={'i8':('int8_t',8),'u8':('uint8_t',8),'i16':('int16_t',16),'u16':('uint16_t',16),'i32':('int32_t',32),'u32':('uint32_t',32),'i64':('int64_t',64),'u64':('uint64_t',64),'f32':('float',0),'f64':('double',0),'bool':('_Bool',1),'i128':('I128',128),'u128':('U128',128),'f16':('_Float16',0)}
VEC={'i32x4':('v4i','i32',4),'f32x4':('v4f','f32',4),'f64x2':('v2d','f64',2),'f32x8':('v8f','f32',8)}
SNIP=["a","hello","Xin chào","0123456789abcdef"]


def generate(seed,N,avx=False):
    R=random.Random(seed)
    def scalar(): return R.choice(['i8','u16','i32','u32','i64','u64','f32','f64','bool','i128','u128','f16','f16'])
    structs=[]
    vecs=['i32x4','f32x4','f64x2']+(['f32x8','f32x8'] if avx else [])
    def mk(kind):
        if kind=='vec': structs.append([('v',R.choice(vecs))])
        elif kind=='big': structs.append([('sc',scalar()),('ar','i64',R.choice([505,509,510,511,512,513,600,1500])),('sc',scalar())])
        else:
            fs=[]
            for i in range(R.randint(1,3)):
                r=R.random()
                if r<.15 and structs:
                    j=R.randrange(len(structs))
                    if not any(f[0]=='ar' and f[2]>9 for f in structs[j]): fs.append(('st',j)); continue
                fs.append(('ar',scalar(),R.randint(1,3)) if r<.3 else ('sc',scalar()))
            structs.append(fs)
    for i in range(14): mk('vec' if i%5==1 else 'big' if i%5==3 else 'n')
    def val(t):
        if t=='bool': return R.choice([True,False])
        if t[0]=='f': return R.randint(-500,500)/4
        b=int(t[1:]); return R.randint(-(2**(b-1))+1,2**(b-1)-1) if t[0]=='i' else R.randint(0,2**b-1)
    def lit(t,v,ax):
        if t=='bool': return ('true' if v else 'false') if ax else str(int(v))
        if t=='f16': return '(%s as f16)'%(('(%rf32)' if v<0 else '%rf32')%v) if ax else '((_Float16)%rf)'%v
        if t[0]=='f': return (repr(v)+(t if t=='f32' else '')) if ax else repr(v)+('f' if t=='f32' else '')
        if t in('i128','u128'):
            m=v&(2**128-1); hi,lo=m>>64,m&(2**64-1)
            return '(((%du64 as %s) << 64) + (%du64 as %s))'%(hi,t,lo,t) if ax else '((%s)(((U128)%dULL<<64)|%dULL))'%(SC[t][0],hi,lo)
        if ax: return str(v)+t
        return '((%s)%d%s)'%(SC[t][0],v,'ULL' if t[0]=='u' else 'LL')
    def tval(ty):
        k=ty[0]
        if k=='sc': return val(ty[1])
        if k=='ar':
            if ty[2]>9: return [val(ty[1]),val(ty[1])]
            return [val(ty[1]) for _ in range(ty[2])]
        if k=='v': return [val(VEC[ty[1]][1]) for _ in range(VEC[ty[1]][2])]
        if k=='s': return R.choice(SNIP)
        return [tval(f) for f in structs[ty[1]]]
    def show(ty,v,ax):
        k=ty[0]
        if k=='sc': return lit(ty[1],v,ax)
        if k=='ar':
            if ty[2]>9: return 'mk%d(%s, %s)'%(ty[2],lit('i64',v[0],1),lit('i64',v[1],1)) if ax else '{[0]=%s,[%d]=%s}'%(lit('i64',v[0],0),ty[2]-1,lit('i64',v[1],0))
            s=', '.join(lit(ty[1],x,ax) for x in v); return '['+s+']' if ax else '{'+s+'}'
        if k=='v':
            s=', '.join(lit(VEC[ty[1]][1],x,ax) for x in v); return '%s.from_array([%s])'%(ty[1],s) if ax else '(%s){%s}'%(VEC[ty[1]][0],s)
        if k=='s': return '"%s"'%v if ax else '(Str){"%s",%d}'%(v,len(v.encode()))
        fs=structs[ty[1]]
        if ax: return 'S%d { '%ty[1]+', '.join('f%d: %s'%(i,show(f,x,1)) for i,(f,x) in enumerate(zip(fs,v)))+' }'
        return '(S%d){'%ty[1]+', '.join(show(f,x,0) for f,x in zip(fs,v))+'}'
    def conds(ty,v,p,ax):   # expressions true on mismatch
        k=ty[0]
        if k=='sc':
            yield ('(%s as f32) != %rf32'%(p,v) if ax and ty[1]=='f16' else '(float)%s != %rf'%(p,v) if ty[1]=='f16' else '%s != %s'%(p,lit(ty[1],v,ax)))
        elif k=='ar':
            idx=[0,ty[2]-1] if ty[2]>9 else range(ty[2])
            for i,x in zip(idx,v): yield from conds(('sc',ty[1]),x,'%s[%d]'%(p,i),ax)
        elif k=='v':
            for i,x in enumerate(v): yield from conds(('sc',VEC[ty[1]][1]),x,('%s.to_array()[%d]' if ax else '%s[%d]')%(p,i),ax)
        elif k=='s':
            if ax: yield '%s != "%s"'%(p,v)
            else: yield 's_ne(%s,"%s",%d)'%(p,v,len(v.encode()))
        else:
            for i,(f,x) in enumerate(zip(structs[ty[1]],v)): yield from conds(f,x,'%s.f%d'%(p,i),ax)
    def tn(ty,ax):
        k=ty[0]
        if k=='sc': return ty[1] if ax else SC[ty[1]][0]
        if k=='v': return ty[1] if ax else VEC[ty[1]][0]
        if k=='s': return 'str' if ax else 'Str'
        return 'S%d'%ty[1]
    C=['#include <stdint.h>','typedef __int128 I128; typedef unsigned __int128 U128; typedef int v4i __attribute__((vector_size(16))); typedef float v4f __attribute__((vector_size(16))); typedef double v2d __attribute__((vector_size(16))); typedef float v8f __attribute__((vector_size(32)));',
     'typedef struct { const char* p; uint64_t n; } Str; static int s_ne(Str s,const char*q,uint64_t n){ if(s.n!=n) return 1; for(uint64_t i=0;i<n;i++) if(s.p[i]!=q[i]) return 1; return 0; }',
     'extern void c_fail(int64_t);','__attribute__((noinline)) void c_clob(void){__asm__ volatile("mov $-1,%%rax\\nmov %%rax,%%rcx\\nmov %%rax,%%rdx\\nmov %%rax,%%rsi\\nmov %%rax,%%rdi\\nmov %%rax,%%r8\\nmov %%rax,%%r9\\nmov %%rax,%%r10\\nmov %%rax,%%r11\\n'+''.join('pcmpeqd %%%%xmm%d,%%%%xmm%d\\n'%(i,i) for i in range(16))+'":::"rax","rcx","rdx","rsi","rdi","r8","r9","r10","r11"'+''.join(',"xmm%d"'%i for i in range(16))+');}']
    A=['module fz2']+['use std.simd.%s'%v for v in vecs[:4]]
    bigs=sorted({f[2] for fs in structs for f in fs if f[0]=='ar' and f[2]>9})
    for b in bigs: A+=['fn mk%d(a: i64, z: i64) -> [%d]i64 { let mut r: [%d]i64 = [0; %d]; r[0] = a; r[%d] = z; r }'%(b,b,b,b,b-1)]
    for i,fs in enumerate(structs):
        def cf(j,f):
            return '%s f%d[%d];'%(SC[f[1]][0],j,f[2]) if f[0]=='ar' else '%s f%d;'%(tn(f,0),j)
        C.append('typedef struct { '+' '.join(cf(j,f) for j,f in enumerate(fs))+' } S%d;'%i)
        A+=['@repr(C)','struct S%d { '%i+', '.join('f%d: %s'%(j,'[%d]%s'%(f[2],f[1]) if f[0]=='ar' else tn(f,1)) for j,f in enumerate(fs))+' }']
    C.append('int64_t c_id(int64_t x){return x;}\ndouble c_idf(double x){return x;}')
    def rty(ret=False):
        r=R.random()
        if r<.42: return ('sc',scalar())
        if r<.55: return ('v',R.choice(vecs))
        if r<.67: return ('s',)
        return ('st',R.randrange(len(structs)))
    ext=['fn c_fail(x: i64);','fn c_clob();','fn c_id(x: i64) -> i64;','fn c_idf(x: f64) -> f64;','fn c_nf() -> i64;']; defs=[];pl=[];main=[]
    for k in range(N):
        ps=[rty() for _ in range(R.randint(0,10))]; r=rty(True); vs=[tval(p) for p in ps]; rv=tval(r)
        cp=', '.join('%s p%d'%(tn(p,0),i) for i,p in enumerate(ps)) or 'void'
        ap=', '.join('p%d: %s'%(i,tn(p,1)) for i,p in enumerate(ps))
        cc=lambda ax:[c for i,p in enumerate(ps) for c in conds(p,vs[i],'p%d'%i,ax)]
        C.append('__attribute__((noinline)) %s c_f%d(%s){'%(tn(r,0),k,cp)+' '.join('if(%s) c_fail(%d);'%(q,k*1000+j) for j,q in enumerate(cc(0)))+' c_clob(); return %s; }'%show(r,rv,0))
        C.append('extern %s ax_f%d(%s);'%(tn(r,0),k,cp))
        C.append('typedef %s (*T%d)(%s); T%d c_ptr%d(void){return c_f%d;}'%(tn(r,0),k,cp,k,k,k))
        ca=', '.join(show(p,v,0) for p,v in zip(ps,vs))
        chk=lambda e,b:' '.join('if(%s) c_fail(%d);'%(q,k*1000+b+j) for j,q in enumerate(conds(r,rv,e,0)))
        C.append('void c_drive%d(T%d f){ %s a=ax_f%d(%s); %s %s b=f(%s); %s }'%(k,k,tn(r,0),k,ca,chk('a',500),tn(r,0),ca,chk('b',600)))
        ty='extern "C" fn(%s) -> %s'%(', '.join(tn(p,1) for p in ps),tn(r,1))
        ext+=['fn c_f%d(%s) -> %s;'%(k,ap,tn(r,1)),'fn c_drive%d(f: %s);'%(k,ty),'fn c_ptr%d() -> %s;'%(k,ty)]
        defs+=['@no_mangle','pub extern "C" fn ax_f%d(%s) -> %s {'%(k,ap,tn(r,1))]
        if k%2: defs.append('    unsafe { c_clob(); }')
        for j,q in enumerate(cc(1)): defs.append('    if %s { unsafe { c_fail(%d) }; }'%(q,k*1000+300+j))
        defs+=['    '+show(r,rv,1),'}']
        aa=', '.join(show(p,v,1) for p,v in zip(ps,vs))
        ak=lambda e,b:['        if %s { c_fail(%d); }'%(q,k*1000+b+j) for j,q in enumerate(conds(r,rv,e,1))]
        pl+=['fn t%d(n: i64) -> i64 {'%k,'    if n > 0 { return t%d(n - 1) + 1; }'%k,'    unsafe {']
        pl+=['        let i%d = c_id(%d);'%(z,z+7) for z in range(6)]+['        let d%d = c_idf(%d.5);'%(z,z+7) for z in range(8)]
        pl+=['        let a = c_f%d(%s);'%(k,aa)]+ak('a',700)+['        let g = c_ptr%d();'%k,'        let b = g(%s);'%aa]+ak('b',800)
        pl+=['        let _ = c_f%d(%s);'%(k,aa),'        c_drive%d(ax_f%d);'%(k,k),'        let e = ax_f%d(%s);'%(k,aa)]+ak('e',850)
        pl+=['        if '+' + '.join('i%d * %d'%(z,z+1) for z in range(6))+' != %d { c_fail(%d); }'%(sum((z+7)*(z+1) for z in range(6)),k*1000+900)]
        pl+=['        if '+' + '.join('d%d * %d.0'%(z,z+1) for z in range(8))+' != %r { c_fail(%d); }'%(sum((z+7.5)*(z+1) for z in range(8)),k*1000+901)]
        pl+=['    }','    0','}']
        main+=['    let x%d = unsafe { c_id(%d) };'%(k,k),'    if t%d(2) != 2 { unsafe { c_fail(%d) }; }'%(k,k*1000+902),'    if x%d != %d { unsafe { c_fail(%d) }; }'%(k,k,k*1000+903)]
    C.append(r'''static int64_t sys(int64_t n,int64_t a,int64_t b,int64_t c){int64_t r;__asm__ volatile("syscall":"=a"(r):"a"(n),"D"(a),"S"(b),"d"(c):"rcx","r11","memory");return r;}
void *memset(void*d,int c,uint64_t n){void*r=d;__asm__ volatile("rep stosb":"+D"(d),"+c"(n):"a"(c):"memory");return r;}
void *memcpy(void*d,const void*s,uint64_t n){void*r=d;__asm__ volatile("rep movsb":"+D"(d),"+S"(s),"+c"(n)::"memory");return r;}
static int nf; void c_fail(int64_t x){ if(nf++>40) return; char b[24]; int i=24; b[--i]='\n'; do{b[--i]='0'+x%10;x/=10;}while(x); sys(1,1,(int64_t)(b+i),24-i);} int64_t c_nf(void){return nf;}''')
    A+=['extern "C" {']+['    '+e for e in ext]+['}']+defs+pl+['fn main() -> i32 {']+main+['    if unsafe { c_nf() } == 0 { 42 } else { 1 }','}']
    return '\n'.join(C)+'\n','\n'.join(A)+'\n'


def run(argv):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main():
    compiler, root, tmp = (os.path.abspath(a) for a in sys.argv[1:4])
    bad = []
    for seed, cases, copt, avx in ((21, 25, "-O1", False), (3, 25, "-O2", False), (7, 20, "-O2", True), (9, 20, "-O0", False)):
        d = os.path.join(tmp, "qa_sysv_fuzz_mixed_%d" % seed)
        os.makedirs(d, exist_ok=True)
        for name, text in zip(("c.c", "a.ax"), generate(seed, cases, avx)):
            with open(os.path.join(d, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        obj = os.path.join(d, "c.o")
        r = run(["clang", "--target=x86_64-linux-gnu", "-c", copt, "-ffreestanding", "-fno-stack-protector", "-w", "-mf16c"] +
                (["-mavx2"] if avx else []) + [os.path.join(d, "c.c"), "-o", obj])
        if r.returncode != 0:
            sys.stderr.write("FAIL: clang:\n%s\n" % r.stdout.decode("utf-8", "replace")[:2000])
            sys.exit(1)
        for opt in ("-O0", "-O1"):
            exe = os.path.join(d, "x" + opt)
            # Large by-value structs in recursive -O0 frames need more than the default stack.
            r = run([compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux", opt,
                     "--stack-reserve", "67108864"] + (["--target-feature=+avx2"] if avx else []) +
                    [os.path.join(d, "a.ax"), obj, "-o", exe])
            if r.returncode != 0:
                bad.append("seed %d %s: build: %s" % (seed, opt, r.stdout.decode("utf-8", "replace")[:600]))
                continue
            p = exe.replace("\\", "/")
            w = run(["wsl.exe", "--exec", "/mnt/" + p[0].lower() + p[2:]] if os.name == "nt" else [exe])
            if w.returncode != 42:
                bad.append("seed %d %s: exit %d, failing checks %r" % (seed, opt, w.returncode, w.stdout[:200]))
    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS qa_sysv_fuzz_mixed")


if __name__ == "__main__":
    main()
