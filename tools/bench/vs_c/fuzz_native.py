#!/usr/bin/env python3
"""Random programs for the native code generator: the interpreter, -O0, -O1 and -O2 must agree.

    python tools/bench/vs_c/fuzz_native.py --axiomc build/axiomc2.exe --std-root std [--seed 1] [--count 60] [--keep DIR]

Each seed gives one program: scalar variables of every width, bool, f64 and i128, live across calls, loops and branches,
variables written on both arms of an `if`, narrow conversions, variables changed through `mut_view`, and values with a
`drop`. Between the uses of those variables come statements whose machine code uses fixed registers: reads and writes of
thread-local variables, calls (direct, indirect, with stack arguments), divisions, shifts by a variable, copies of whole
structs, atomic operations of every width, `i128` and `f16` conversions, float remainders and vector operations. Functions
without calls and with more live variables than registers make the register allocator hand out every register, and values
that live only across one such instruction show a wrong mask of it.
A difference in the output or the exit code is reported with its seed and makes the command fail.
"""
import argparse
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

T=["i8","u8","i16","u16","i32","u32","i64","u64","usize","bool","f64","i128"]
INT=[t for t in T if t not in("bool","f64")]
ATOMIC=["i64","u8","i16","u32","i8"]
TLS=[("TA","i64"),("TB","u8"),("TC","u16"),("TD","i32"),("TE","i128"),("TF","bool"),("TG","f64")]
BITS={"i8":8,"u8":8,"i16":16,"u16":16,"i32":32,"u32":32,"i64":64,"u64":64,"usize":64,"i128":128}
def gen(seed):
    R=random.Random(seed); L=[]; tmp=[0]
    simd=seed%5==0  # importing std.simd makes a build twenty times slower
    def lit(t):
        if t=="bool": return R.choice(["true","false"])
        if t=="f64": return "%d.%d"%(R.randrange(0,50),R.choice([0,5,25]))
        b=BITS[t]; hi=(1<<min(b-1,31))-1
        return "%d%s"%(R.choice([0,1,2,3,7,R.randrange(0,hi+1),hi]),t)
    def ex(t,V,d=0):
        c=[v for v,ty in V if ty==t]; r=R.random()
        if d>2 or r<0.35: return R.choice(c) if c and R.random()<0.85 else lit(t)
        if t=="bool":
            q=R.random()
            if q<0.6:
                u=R.choice(INT+["f64"]); return "(%s %s %s)"%(ex(u,V,d+1),R.choice(["<","<=",">",">=","==","!="]),ex(u,V,d+1))
            if q<0.8: return "(%s %s %s)"%(ex(t,V,d+1),R.choice(["&&","||"]),ex(t,V,d+1))
            return "(!%s)"%ex(t,V,d+1)
        if t=="f64":
            if r<0.5:
                return "(((%s) & 15i32) as f64)"%ex("i32",V,d+1)
            return "(%s %s %s)"%(ex(t,V,d+1),R.choice(["+","-"]),ex(t,V,d+1)) if d<2 else lit(t)
        if r<0.5:
            u=R.choice([x for x in INT if x!=t]); return "(%s as %s)"%(ex(u,V,d+1),t)
        if r<0.58: return "mix_%s(%s, %s)"%(t,ex(t,V,d+1),ex("i32",V,d+1))
        if r<0.64: return "(if %s { %s } else { %s })"%(ex("bool",V,d+1),ex(t,V,d+1),ex(t,V,d+1))
        if r<0.7: return "(%s / ((%s & 7%s) + 1%s))"%(ex(t,V,d+1),ex(t,V,d+1),t,t)
        if r<0.76: return "(%s %s %d%s)"%(ex(t,V,d+1),R.choice(["<<",">>"]),R.randrange(0,min(BITS[t],64)),t)
        # masked add/sub/mul stay inside the type
        if r<0.9:
            h=BITS[t]//2-1; m=(1<<min(h,30))-1
            op=R.choice(["+","*","-"]); a="(%s & %d%s)"%(ex(t,V,d+1),m,t); b="(%s & %d%s)"%(ex(t,V,d+1),m,t)
            if op=="-" and t[0]=="u": a="(%s + %d%s)"%(a,m,t)
            return "(%s %s %s)"%(a,op,b)
        return "(%s %s %s)"%(ex(t,V,d+1),R.choice(["&","|","^"]),ex(t,V,d+1))
    def show(v,t,ind):
        if t=="bool": return "%sprint_int(if %s { 1i64 } else { 0i64 })\n%sprint(\" \")"%(ind,v,ind)
        if t=="i128": return "%sprint_int((%s ^ (%s >> 64i128)) as i64)\n%sprint(\" \")"%(ind,v,v,ind)
        if t=="f64": return "%sprint_int((%s * 4.0) as i64)\n%sprint(\" \")"%(ind,v,ind)
        return "%sprint_int(%s as i64)\n%sprint(\" \")"%(ind,v,ind)
    def new(): tmp[0]+=1; return "v%d"%tmp[0]
    # An i64 expression whose machine code has fixed registers, without a call; `k` picks the kind of instruction.
    def inline(k,x,y):
        at=R.choice(ATOMIC); a="a_"+at; m="(%s & 127i64) as %s"%(x,at); op=R.choice(["<<",">>"])
        if k==0: return "(unsafe { %s } as i64)"%R.choice(TLS)[0]
        if k==1: return "((%s & 4294967295i64) / ((%s & 63i64) + 1i64))"%(x,y)
        if k==2: return "((%s as u64) / (((%s as u64) & 1023u64) + 1u64)) as i64"%(x,y)
        if k==3: return "((%s & 65535i64) %s (%s & 31i64))"%(x,op,y)
        if k==4: return "((%s as u32 >> (%s as u32 & 7u32)) as i64)"%(x,y)
        if k==5: return "(%s.fetch_%s(%s, Ordering.SeqCst) as i64)"%(a,R.choice(["add","sub"]),m)
        if k==6: return "(%s.fetch_%s(%s, Ordering.SeqCst) as i64)"%(a,R.choice(["and","or","xor"]),m)
        if k==7: return "(%s.swap(%s, Ordering.SeqCst) as i64)"%(a,m)
        if k==8: return "(%s.compare_exchange(%s, (%s & 127i64) as %s, Ordering.SeqCst, Ordering.SeqCst).val as i64)"%(a,R.choice([m,a+".load(Ordering.SeqCst)"]),y,at)
        if k==9 and R.random()<0.5: return "((((%s as u64 as u128) << 64u128 | (%s as u64 as u128)) %s ((%s & 1048575i64) as u128 + 3u128)) as i64)"%(x,y,R.choice("/%"),x)
        if k==9: return "((((%s as i128) << 64i128 | (%s as u64 as i128)) / ((%s & 1048575i64) as i128 + 3i128)) as i64)"%(x,y,x)
        if k==10: return "((((%s as i128) << (%s & 63i64) as i128) >> (%s & 31i64) as i128) as i64)"%(x,y,x)
        if k==11: return "((%s as u64 as u128) as f64 / 1024.0) as i64"%x
        if k==12: return "(((%s & 1048575i64) as f64 * 3.0) as i128 as i64)"%x
        if k==13: return "((((%s & 1023i64) as f64) %% (((%s & 7i64) as f64) + 1.5)) * 8.0) as i64"%(x,y)
        if k==14: return "((((%s & 511i64) as f32) as f16) as f32 * 2.0f32) as i64"%x
        if k==15: return "(((%s & 255i64) as f64) as f16) as f64 as i64"%x
        if k==16: return "(((%s & 2147483647i64) as u64 * (%s & 1023i64) as u64) as i64)"%(x,y)
        if k==17: return "(((%s & 1048575i64) as i128 * (%s & 1023i64) as i128) as i64)"%(x,y)
        if k==19: return "(i32x4.from_array([(%s & 255i64) as i32, 3, (%s & 255i64) as i32, 1]).reduce_add() as i64)"%(x,y)
        return "(if %s < %s { %s } else { %s })"%(x,y,y,x)
    # A function without calls and with more live variables than registers, so that every register is handed out. It uses
    # one or two kinds of `inline`: a register that one instruction writes would otherwise be avoided because of another.
    def leaf(name):
        ks=R.sample(range(20 if simd else 19),R.choice([1,1,2])); W=["a%d"%i for i in range(6)]; N=R.randrange(8,16); out=[]
        S=["i64","i64","i64","i32","u8","u32","i16","bool"]; V=[]
        out.append("fn %s(%s) -> i64 {"%(name,", ".join(w+": i64" for w in W)))
        if set(ks)&{5,6,7,8}:
            for t in ATOMIC: out.append("    let a_%s: Atomic<%s> = Atomic.new(%s)"%(t,t,lit(t)))
        def rd():
            v,t=R.choice(V); return "(if %s { 5i64 } else { 9i64 })"%v if t=="bool" else v if t=="i64" else "(%s as i64)"%v
        def val(t,e): return "%s > %s"%(e,rd()) if t=="bool" else e if t=="i64" else "(%s) as %s"%(e,t)
        def e():
            q=R.random()
            if q<0.4: return "%s %s %s"%(rd(),R.choice(["^","&","|"]),rd())
            if q<0.55: return "(%s & 1048575i64) + (%s & 1023i64)"%(rd(),rd())
            return "(%s) ^ %s"%(inline(R.choice(ks),rd(),rd()),rd())
        for w in W: V.append((w,"i64"))
        for i in range(N):
            t=R.choice(S); out.append("    let mut w%d: %s = %s"%(i,t,val(t,"a%d ^ %di64"%(R.randrange(6),R.randrange(1,999))))); V.append(("w%d"%i,t))
        M=V[6:]
        def body(ind,d,k):
            for _ in range(k):
                q=R.random(); v,t=R.choice(M)
                if q<0.3 and 0 in ks:
                    tl,tt=R.choice(TLS[:4]); w=R.choice(V[:6])[0]
                    out.append("%sunsafe { %s = %s }"%(ind,tl,val(tt,R.choice([w,"%s ^ %s"%(w,rd())]))))
                elif q<0.3 and set(ks)&{14,15} and R.random()<0.6:
                    # the two directions of an `f16` conversion apart, so that a value lives across only one of them
                    # (divided by 2^23 the value is a subnormal `f16`, which has a code path of its own)
                    h,x,y=[new().replace("v","t") for _ in range(3)]; f=R.choice(["f32","f64"]); sc=" %s 8388608.0"+("f32" if f=="f32" else ""); sub=R.random()<0.4; w=R.choice(V[:6])[0]; n=R.randrange(1,99)
                    s1="%slet %s = ((%s & 255i64) as %s%s) as f16"%(ind,h,rd(),f,sc%"/" if sub else ""); s2="%slet %s: i64 = %s ^ %d"%(ind,x,w,n)
                    if R.random()<0.5: out.extend([s1,s2]); e2="(%s as %s%s) as i64"%(h,f,sc%"*" if sub else ""); out.append("%slet %s = (%s) ^ %s"%(ind,y,e2,x)); out.append("%s%s = %s"%(ind,v,val(t,y)))
                    else: out.extend([s2,s1,"%slet %s = %s ^ %s"%(ind,y,x,rd()),"%s%s = %s"%(ind,v,val(t,"((%s as %s%s) as i64) ^ %s"%(h,f,sc%"*" if sub else "",y)))])
                elif q<0.3:
                    # `t` lives only across the instruction, so its interval has few other registers to avoid
                    x=new().replace("v","t"); w=R.choice(V[:6])[0]; y=new().replace("v","t")
                    out.append("%slet %s: i64 = %s"%(ind,x,R.choice(["%s ^ %d"%(w,R.randrange(1,99)),w,"%s & %s"%(w,rd())])))
                    out.append("%slet %s = %s"%(ind,y,inline(R.choice(ks),R.choice([w,rd()]),rd())))
                    out.append("%s%s = %s"%(ind,v,val(t,"%s ^ %s"%(x,y))))
                elif q<0.72: out.append("%s%s = %s"%(ind,v,val(t,e())))
                elif q<0.8: x=new().replace("v","t"); out.append("%slet %s = %s"%(ind,x,inline(R.choice(ks),rd(),rd()))); out.append("%s%s = %s"%(ind,v,val(t,"%s ^ %s"%(x,rd()))))
                elif d<2 and q<0.9: out.append("%sif %s < %s {"%(ind,rd(),rd())); body(ind+"    ",d+1,R.randrange(1,4)); out.append(ind+"}")
                elif d<2:
                    i=new().replace("v","c"); out.append("%slet mut %s: i64 = 0"%(ind,i)); out.append("%swhile %s < %d {"%(ind,i,R.randrange(2,5))); body(ind+"    ",d+1,R.randrange(1,5)); out.append("%s    %s = %s + 1"%(ind,i,i)); out.append(ind+"}")
        body("    ",0,R.randrange(6,16))
        if set(ks)&{5,6,7,8}:
            for t in ATOMIC: out.append("    print_int(a_%s.load(Ordering.SeqCst) as i64)"%t); out.append("    print(\" \")")
        out.append("    "+" ^ ".join("(if %s { %d } else { 0 })"%(v,1<<i) if t=="bool" else "((%s as i64) << %di64)"%(v,i%7) for i,(v,t) in enumerate(V))); out.append("}"); out.append("")
        return out
    # One statement whose machine code has fixed registers; `x` is an i64 variable or expression of the program.
    def fixed(V,ind):
        x=ex("i64",V,1); y=ex("i64",V,1); at=R.choice(ATOMIC); a="a_"+at; m="(%s & 127i64) as %s"%(x,at)
        out=[v for v,ty in V if v.startswith("v") and ty in("i64","i32","u8","u16","u64")]
        if not out: return
        o,ot=R.choice([(v,ty) for v,ty in V if v in out]); n=new().replace("v","t")
        k=R.randrange(20 if simd else 19)
        if k<=2:
            tl,tt=R.choice(TLS)
            if R.random()<0.35: L.append("%sunsafe { %s = %s }"%(ind,tl,ex(tt,V,1))); return
            e="unsafe { %s } as i64"%tl
        elif k==3: e="(%s / ((%s & 63i64) + 1i64)) ^ (%s %% ((%s & 31i64) + 3i64))"%(x,y,y,x)
        elif k==4: e="((%s as u64) / (((%s as u64) & 1023u64) + 1u64) + (((%s as u8) %% ((%s as u8 & 15u8) + 1u8)) as u64)) as i64"%(x,y,x,y)
        elif k==5: e="(%s %s (%s & 31i64)) ^ ((%s as u32 >> (%s as u32 & 7u32)) as i64)"%(x,R.choice(["<<",">>"]),y,y,x)
        elif k==6: L.append("%slet %sb = big"%(ind,n)); L.append("%sbig.b[(%s & 7i64) as usize] = %s"%(ind,x,y)); e="(%sb.b[(%s & 7i64) as usize] ^ (big.c as i64))"%(n,y)
        elif k==7: L.append("%slet %sq = small"%(ind,n)); L.append("%ssmall = Small { a: (%s & 1048575i64) as i32, b: %sq.a, c: %sq.b ^ 5i32 }"%(ind,x,n,n)); e="(%sq.c as i64) ^ (small.b as i64)"%n
        elif k==8: e="%s.fetch_%s(%s, Ordering.SeqCst) as i64"%(a,R.choice(["add","sub","and","or","xor"]),m)
        elif k==9: e="%s.swap(%s, Ordering.SeqCst) as i64"%(a,m)
        elif k==10: e="%s.compare_exchange(%s, %s, Ordering.SeqCst, Ordering.SeqCst).val as i64"%(a,R.choice([m,a+".load(Ordering.SeqCst)"]),"(%s & 127i64) as %s"%(y,at))
        elif k==11: L.append("%s%s.store(%s, Ordering.%s)"%(ind,a,m,R.choice(["SeqCst","Release"]))); e="%s.load(Ordering.Acquire) as i64"%a
        elif k==12: e="six(%s, %s, %s, %s, %s, %s)"%(x,y,ex("u8",V,2),ex("i32",V,2),ex("u16",V,2),ex("bool",V,2))
        elif k==13: L.append("%slet %sf: fn(i64) -> i64 = if %s { twist } else { flip }"%(ind,n,ex("bool",V,1))); e="%sf(%s)"%(n,x)
        elif k==14: e="(((%s as i128) << 64i128 | (%s as u64 as i128)) / ((%s & 1048575i64) as i128 + 3i128)) as i64"%(x,y,x)
        elif k==15: e="((((%s as i128) << (%s & 63i64) as i128) >> (%s & 31i64) as i128) as f64 / 1024.0) as i128 as i64"%(x,y,x)
        elif k==16: e="(((((%s & 1023i64) as f64) %% (((%s & 7i64) as f64) + 1.5)) * 8.0) as i64)"%(x,y)
        elif k==17: e="((((%s & 511i64) as f32) as f16) as f32 * 2.0f32) as i64 + (((%s & 255i64) as f64) as f16) as f64 as i64"%(x,y)
        elif k==18:
            f=lambda: inline(R.randrange(19),ex("i64",V,2),ex("i64",V,2))
            e="six(%s, %s, (%s) as u8, (%s) as i32, (%s) as u16, %s)"%(R.choice([x,f()]),f(),R.choice([y,f()]),f(),f(),ex("bool",V,2))
        else:
            L.append("%svec = vec %s i32x4.from_array([(%s & 255i64) as i32, 3, (%s & 255i64) as i32, 1])"%(ind,R.choice(["+","^","-"]),x,y))
            L.append("%svec = vec & i32x4.splat(65535)"%ind); e="vec.reduce_add() as i64"
        L.append("%slet %s: i64 = %s"%(ind,n,e))
        L.append("%s%s = %s ^ (%s as %s)"%(ind,o,o,n,ot) if ot!="i64" else "%s%s = %s ^ %s"%(ind,o,o,n))
    def block(V,ind,depth,k,loop):
        V=list(V); mut=[x for x in V if x[0].startswith("v")]
        for _ in range(k):
            r=R.random(); mut=[x for x in V if x[0].startswith("v")]
            if r<0.25 or not mut:
                t=R.choice(T); v=new()
                if R.random()<0.25:
                    L.append("%slet mut %s: %s"%(ind,v,t)); c=ex("bool",V)
                    L.append("%sif %s { %s = %s } else { %s = %s }"%(ind,c,v,ex(t,V),v,ex(t,V)))
                else: L.append("%slet mut %s: %s = %s"%(ind,v,t,ex(t,V)))
                V.append((v,t))
            elif r<0.45: fixed(V,ind)
            elif r<0.66:
                v,t=R.choice(mut); L.append("%s%s = %s"%(ind,v,ex(t,V)))
            elif r<0.76 and depth<3:
                L.append("%sif %s {"%(ind,ex("bool",V))); block(V,ind+"    ",depth+1,R.randrange(1,4),loop)
                if R.random()<0.5: L.append("%s} else {"%ind); block(V,ind+"    ",depth+1,R.randrange(1,4),loop)
                L.append("%s}"%ind)
            elif r<0.84 and depth<3:
                i=new().replace("v","c"); L.append("%slet mut %s: i32 = 0"%(ind,i)); L.append("%swhile %s < %d {"%(ind,i,R.randrange(1,6))); L.append("%s    %s = %s + 1"%(ind,i,i))
                block(V+[(i,"i32")],ind+"    ",depth+1,R.randrange(2,6),True); L.append("%s}"%ind)
            elif r<0.87 and loop: L.append("%sif %s { %s }"%(ind,ex("bool",V),R.choice(["break","continue"])))
            elif r<0.9:
                n=new().replace("v","n"); L.append("%slet %s = Noisy { id: %s }"%(ind,n,ex("i32",V)))
            elif r<0.94:
                v,t=R.choice(mut)
                if t in("i32","i64","u8"): L.append("%sbump_%s(mut_view(%s))"%(ind,t,v))
            else:
                v,t=R.choice(V); L.append(show(v,t,ind))
        return V
    P=["// test: run","","use std.sync.atomic.Atomic","use std.sync.atomic.Ordering","use std.simd.i32x4" if simd else "",""]
    for n,t in TLS: P+=["@thread_local","static mut %s: %s = %s"%(n,t,lit(t)),""]
    P+=["@derive(Copy)","struct Big {","    a: i64,","    b: [9]i64,","    c: u8,","}","",
        "@derive(Copy)","struct Small {","    a: i32,","    b: i32,","    c: i32,","}","",
        "fn six(a: i64, b: i64, c: u8, d: i32, e: u16, f: bool) -> i64 {",
        "    let mut r = a ^ (b >> 3i64) ^ (c as i64)","    if f { r = r ^ (d as i64) }","    r ^ (e as i64)","}","",
        "fn twist(a: i64) -> i64 {","    (a >> 1i64) ^ 90i64","}","","fn flip(a: i64) -> i64 {","    a ^ -1i64","}","","struct Noisy {","    id: i32,","}","","impl Drop for Noisy {","    fn drop(self: mut_view<Noisy>) {","        print_int(self.id as i64)","        print(\"d \")","    }","}",""]
    for t in INT: P+=["fn mix_%s(a: %s, b: i32) -> %s {"%(t,t,t),"    if b & 1 == 0 { return a }","    (a >> 1%s) ^ ((b & 63i32) as %s)"%(t,t),"}",""]
    for t in("i32","i64","u8"): P+=["fn bump_%s(p: mut_view<%s>) {"%(t,t),"    *p = (*p >> 1%s) + 3%s"%(t,t),"}",""]
    for f in range(2):
        L.clear(); ps=[("p%d"%i,R.choice(T)) for i in range(R.randrange(3,7))]
        L.append("    let mut big = Big { a: 1i64, b: [%d; 9], c: 5u8 }"%R.randrange(1,99))
        L.append("    let mut small = Small { a: 1, b: 2, c: 3 }")
        if simd: L.append("    let mut vec = i32x4.splat(%d)"%R.randrange(1,99))
        for t in ATOMIC: L.append("    let a_%s: Atomic<%s> = Atomic.new(%s)"%(t,t,lit(t)))
        V=block(ps,"    ",0,R.randrange(8,18),False)
        for t in ATOMIC: L.append("    print_int(a_%s.load(Ordering.SeqCst) as i64)"%t); L.append("    print(\" \")")
        for v,t in V: L.append(show(v,t,"    "))
        L.append("    print(\"\\n\")")
        P+=["fn f%d(%s) {"%(f,", ".join("%s: %s"%x for x in ps))]+L+["}",""]
        if f==0: args0=ps
        else: args1=ps
    for f in range(6): P+=leaf("g%d"%f)
    P+=["fn show_tls() {"]
    for n,t in TLS: P+=["    let c%s = unsafe { %s }"%(n,n),show("c"+n,t,"    ")]
    P+=["    print(\"\\n\")","}","","fn main() -> i32 {"]
    for f in range(6):
        for _ in range(2): P+=["    print_int(g%d(%s))"%(f,", ".join(lit("i64") if R.random()<0.5 else "%di64"%R.randrange(1<<62) for _ in range(6))),"    print(\"\\n\")","    show_tls()"]
    for f,ps in((0,args0),(1,args1)):
        for _ in range(3): P+=["    f%d(%s)"%(f,", ".join(lit(t) for _,t in ps)),"    show_tls()"]
    P+=["    0","}"]
    return "\n".join(P)+"\n"


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=timeout)
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return "timeout", b""


def check_seed(s, axiomc, std, tmp, keep):
    src = os.path.join(keep or tmp, "g%d.ax" % s)
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write(gen(s))
    want = run([axiomc, "run", src] + std, 120)
    if want[0] != 0 or not want[1]:
        print("seed %d: the interpreter ended with %s" % (s, want[0]), flush=True)
        return 1
    bad = 0
    for o in ("-O0", "-O1", "-O2"):
        exe = os.path.join(tmp, "g%d%s.exe" % (s, o))
        b = run([axiomc, "build", src, "-o", exe, o] + std, 300)
        got = run([exe], 60) if b[0] == 0 else ("build failed (%s)" % b[0], b"")
        if got != want:
            print("seed %d %s: exit %s instead of %s, output %s" % (s, o, got[0], want[0], "same" if got[1] == want[1] else "different"), flush=True)
            bad += 1
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--axiomc", required=True)
    ap.add_argument("--std-root")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--keep", help="write the programs to this folder and keep them")
    a = ap.parse_args()
    axiomc = os.path.abspath(a.axiomc)
    std = ["--std-root", a.std_root] if a.std_root else []
    with tempfile.TemporaryDirectory() as tmp:
        if a.keep:
            os.makedirs(a.keep, exist_ok=True)
        seeds = range(a.seed, a.seed + a.count)
        if a.jobs > 1:
            with ThreadPoolExecutor(max_workers=a.jobs) as ex:
                bad = sum(ex.map(lambda s: check_seed(s, axiomc, std, tmp, a.keep), seeds))
        else:
            bad = sum(check_seed(s, axiomc, std, tmp, a.keep) for s in seeds)
    print("%d programs, %d differences" % (a.count, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
