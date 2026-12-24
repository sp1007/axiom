#!/usr/bin/env python3
"""Random programs for the native code generator: the interpreter, -O0 and -O1 must agree.

    python tools/bench/vs_c/fuzz_native.py --axiomc build/axiomc2.exe --std-root std [--seed 1] [--count 60] [--keep DIR]

Each seed gives one program: scalar variables of every width, bool, f64 and i128, live across calls, loops and branches,
variables written on both arms of an `if`, narrow conversions, variables changed through `mut_view`, and values with a
`drop`. A difference in the output or the exit code is reported with its seed and makes the command fail.
"""
import argparse
import os
import random
import subprocess
import sys
import tempfile

T=["i8","u8","i16","u16","i32","u32","i64","u64","usize","bool","f64","i128"]
INT=[t for t in T if t not in("bool","f64")]
BITS={"i8":8,"u8":8,"i16":16,"u16":16,"i32":32,"u32":32,"i64":64,"u64":64,"usize":64,"i128":128}
def gen(seed):
    R=random.Random(seed); L=[]; tmp=[0]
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
            return "((%s & %d%s) %s (%s & %d%s))"%(ex(t,V,d+1),m,t,R.choice(["+","*","+"]),ex(t,V,d+1),m,t)
        return "(%s %s %s)"%(ex(t,V,d+1),R.choice(["&","|","^"]),ex(t,V,d+1))
    def show(v,t,ind):
        if t=="bool": return "%sprint_int(if %s { 1i64 } else { 0i64 })\n%sprint(\" \")"%(ind,v,ind)
        if t=="i128": return "%sprint_int((%s ^ (%s >> 64i128)) as i64)\n%sprint(\" \")"%(ind,v,v,ind)
        if t=="f64": return "%sprint_int((%s * 4.0) as i64)\n%sprint(\" \")"%(ind,v,ind)
        return "%sprint_int(%s as i64)\n%sprint(\" \")"%(ind,v,ind)
    def new(): tmp[0]+=1; return "v%d"%tmp[0]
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
            elif r<0.6:
                v,t=R.choice(mut); L.append("%s%s = %s"%(ind,v,ex(t,V)))
            elif r<0.72 and depth<3:
                L.append("%sif %s {"%(ind,ex("bool",V))); block(V,ind+"    ",depth+1,R.randrange(1,4),loop)
                if R.random()<0.5: L.append("%s} else {"%ind); block(V,ind+"    ",depth+1,R.randrange(1,4),loop)
                L.append("%s}"%ind)
            elif r<0.82 and depth<3:
                i=new().replace("v","c"); L.append("%slet mut %s: i32 = 0"%(ind,i)); L.append("%swhile %s < %d {"%(ind,i,R.randrange(1,6))); L.append("%s    %s = %s + 1"%(ind,i,i))
                block(V+[(i,"i32")],ind+"    ",depth+1,R.randrange(2,6),True); L.append("%s}"%ind)
            elif r<0.86 and loop: L.append("%sif %s { %s }"%(ind,ex("bool",V),R.choice(["break","continue"])))
            elif r<0.9:
                n=new().replace("v","n"); L.append("%slet %s = Noisy { id: %s }"%(ind,n,ex("i32",V)))
            elif r<0.94:
                v,t=R.choice(mut)
                if t in("i32","i64","u8"): L.append("%sbump_%s(mut_view(%s))"%(ind,t,v))
            else:
                v,t=R.choice(V); L.append(show(v,t,ind))
        return V
    P=["// test: run","","struct Noisy {","    id: i32,","}","","impl Drop for Noisy {","    fn drop(self: mut_view<Noisy>) {","        print_int(self.id as i64)","        print(\"d \")","    }","}",""]
    for t in INT: P+=["fn mix_%s(a: %s, b: i32) -> %s {"%(t,t,t),"    if b & 1 == 0 { return a }","    (a >> 1%s) ^ ((b & 63i32) as %s)"%(t,t),"}",""]
    for t in("i32","i64","u8"): P+=["fn bump_%s(p: mut_view<%s>) {"%(t,t),"    *p = (*p >> 1%s) + 3%s"%(t,t),"}",""]
    for f in range(2):
        L.clear(); ps=[("p%d"%i,R.choice(T)) for i in range(R.randrange(3,7))]
        V=block(ps,"    ",0,R.randrange(8,18),False)
        for v,t in V: L.append(show(v,t,"    "))
        L.append("    print(\"\\n\")")
        P+=["fn f%d(%s) {"%(f,", ".join("%s: %s"%x for x in ps))]+L+["}",""]
        if f==0: args0=ps
        else: args1=ps
    P+=["fn main() -> i32 {"]
    for f,ps in((0,args0),(1,args1)):
        for _ in range(3): P.append("    f%d(%s)"%(f,", ".join(lit(t) for _,t in ps)))
    P+=["    0","}"]
    return "\n".join(P)+"\n"


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=timeout)
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired:
        return "timeout", b""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--axiomc", required=True)
    ap.add_argument("--std-root")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--count", type=int, default=60)
    ap.add_argument("--keep", help="write the programs to this folder and keep them")
    a = ap.parse_args()
    axiomc = os.path.abspath(a.axiomc)
    std = ["--std-root", a.std_root] if a.std_root else []
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        if a.keep:
            os.makedirs(a.keep, exist_ok=True)
        for s in range(a.seed, a.seed + a.count):
            src = os.path.join(a.keep or tmp, "g%d.ax" % s)
            with open(src, "w", encoding="utf-8", newline="\n") as f:
                f.write(gen(s))
            want = run([axiomc, "run", src] + std, 120)
            if want[0] != 0 or not want[1]:
                # A generated program must run to its end: anything else would make the comparison worthless.
                print("seed %d: the interpreter ended with %s" % (s, want[0]))
                bad += 1
                continue
            for o in ("-O0", "-O1"):
                exe = os.path.join(tmp, "g%d%s.exe" % (s, o))
                b = run([axiomc, "build", src, "-o", exe, o] + std, 300)
                got = run([exe], 60) if b[0] == 0 else ("build failed (%s)" % b[0], b"")
                if got != want:
                    print("seed %d %s: exit %s instead of %s, output %s" % (s, o, got[0], want[0], "same" if got[1] == want[1] else "different"))
                    bad += 1
    print("%d programs, %d differences" % (a.count, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
