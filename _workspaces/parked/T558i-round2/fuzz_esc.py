# Random ways for a refilling closure through wrappers, blocks, functions and threads. fuzz_esc.py seed count [native]
# Oracle: an accepted program creates and drops each value once, never exits with an error, and no value is read after its drop:
# every printed v is the id of a live value at the time of the print of that thread.
import random,sys,os,subprocess,re,collections
D=os.path.dirname(os.path.abspath(__file__))+"/"; S="D:/projects/compiler/new lang/build-snap-T558i"
CC=os.environ.get("AXC",D+"n1.exe"); O=D+"fz/"; os.makedirs(O,exist_ok=True)
P='''use std.core.result.Result
use std.thread.Builder
use std.thread.JoinHandle
use std.thread.Scope
use std.thread.scope
use std.thread.spawn
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); self.x = -5; } }
fn mk(x: i32) -> R { print("n"); print_int(x as i64); print(" "); R { x: x } }
fn step(r: R) -> R { mk(r.x + 1) }
fn pv(n: i32) { print("v"); print_int(n as i64); print(" "); }
fn dirty(n: i32) -> i32 { let a = [n; 64]; let mut s = 0; for v in a { s = s + v; }; s }
fn show(h: JoinHandle<i32>) { match h.join() { Result.Ok(v) => pv(v), Result.Err(e) => print("err ") } }
struct S<F> { k: i32, f: F }
struct N<F> { s: S<F>, t: (i32, i32) }
enum E<F> { A(F), B(i32) }
fn id<F>(f: F) -> F { f }
fn wrap<F>(f: F) -> S<F> { S { k: 1, f: f } }
fn put<F>(s: mut_view<Option<F>>, f: F) { *s = Option.Some(f); }
fn twice<F: FnMut<i32>>(f: F) -> i32 { let mut g = f; let a = g(); a + g() - g() }
fn once<F: FnOnce<i32>>(f: F) -> i32 { f() }
fn often<F: FnMut<i32> + Send>(f: F) -> i32 { let mut g = f; g(); g() }
fn go<F: FnOnce<i32> + Send>(f: F) -> JoinHandle<i32> { spawn(f) }
fn go2<F: FnOnce<i32> + Send>(f: F) -> JoinHandle<i32> { let s = wrap(f); spawn(|| -> i32 { let g = s.f; g() }) }
'''
class G:
    def __init__(s,r): s.r=r; s.n=0
    def v(s,p="c"): s.n+=1; return p+str(s.n)
    def clos(s,w):
        r=s.r
        return r.choice(["|| -> i32 { %s = step(%s); %s.x }"%(w,w,w),"|| -> i32 { let k = %s.x + 1; drop(%s); %s = mk(k); %s.x }"%(w,w,w,w),
          "|| -> i32 { let o = id(%s); %s = step(o); %s.x }"%(w,w,w),"|| -> i32 { %s = id(step(%s)); pv(%s.x); %s.x }"%(w,w,w,w)])
    def wrap(s,c,out):   # name of a variable with the closure -> statements, name of a callable variable
        r=s.r; k=r.randint(0,10); a=s.v(); b=s.v()
        if k==0: out.append("let mut %s = S { k: 2, f: %s }; let mut %s = %s.f;"%(a,c,b,a))
        elif k==1: out.append("let mut %s = (3, %s); let mut %s = %s.1;"%(a,c,b,a))
        elif k==2: out.append("let mut %s = id(%s); let mut %s = %s;"%(a,c,b,a))
        elif k==3: out.append("let mut %s = || -> i32 { %s() }; let mut %s = %s;"%(a,c,b,a))
        elif k==4: out.append("let mut %s = wrap(%s); let mut %s = || -> i32 { (%s.f)() };"%(a,c,b,a))
        elif k==5: out.append("let mut %s = Option.Some(%s); let mut %s = || -> i32 { match %s { Option.Some(q) => { let mut z = q; z() }, Option.None => 0 } };"%(a,c,b,a))
        elif k==6: out.append("let %s = N { s: S { k: 1, f: %s }, t: (1, 2) }; let mut %s = %s.s.f;"%(a,c,b,a))
        elif k==7: out.append("let mut %s = { %s };  let mut %s = %s;"%(a,c,b,a))
        elif k==8: out.append("let mut %s = Option.None; put(mut_view(%s), %s); let mut %s = || -> i32 { match %s { Option.Some(q) => { let mut z = q; z() }, Option.None => 0 } };"%(a,a,c,b,a))
        elif k==9: out.append("let %s = E.A(%s); let mut %s = || -> i32 { match %s { E.A(q) => { let mut z = q; z() }, E.B(n) => n } };"%(a,c,b,a))
        else: out.append("let mut %s = if dirty(1) > 0 { %s } else { %s };"%(b,c,c))
        return b
    def use(s,c,out,th):
        r=s.r; k=r.randint(0,9 if th else 5)
        if k<=1: out.append("pv(%s());"%c)
        elif k==2: out.append("pv(twice(%s));"%c)
        elif k==3: out.append("pv(once(%s));"%c)
        elif k==4: out.append("pv(often(%s));"%c)
        elif k==5: out.append("pv(once(|| -> i32 { %s() }));"%c)
        elif k==6: out.append("show(spawn(|| -> i32 { %s() }));"%c)
        elif k==7: out.append("show(go(%s));"%c)
        elif k==8: out.append("show(go2(%s));"%c)
        else: out.append("let _z%d: i32 = scope(|s: view<Scope>| -> i32 { let h = s.spawn(|| -> i32 { %s() }); 0 });"%(s.n,c)); s.n+=1
    def prog(s):
        r=s.r; form=r.randint(0,5); w="w"; o=["let mut w = mk(%d);"%r.randint(1,9),"let mut c0 = %s;"%s.clos(w)]; c="c0"
        for _ in range(r.randint(0,3)): c=s.wrap(c,o)
        if form==0:
            for _ in range(r.randint(1,3)): s.use(c,o,True)
            if r.random()<.5: o.append("pv(w.x);")
            m=" ".join(o); f=""
        elif form==1:   # leaves the block
            m="let mut e = { %s %s }; pv(dirty(2)); "%(" ".join(o),c); l=[]; [s.use("e",l,True) for _ in range(r.randint(1,2))]; m+=" ".join(l); f=""
        elif form==2:   # the thread outlives the function
            f="fn t() -> JoinHandle<i32> { %s %s }\n"%(" ".join(o),r.choice(["spawn(|| -> i32 { %s() })","go(%s)","go2(%s)","go(|| -> i32 { %s() })","spawn(%s)"])%c); m="let h = t(); show(h);"
        elif form==3:   # scoped thread with a variable of the scope's closure
            m="let _z: i32 = scope(|s: view<Scope>| -> i32 { %s let h = s.spawn(|| -> i32 { %s() }); 0 });"%(" ".join(o),c); f=""
        elif form==4:   # kept in a slot over a block or closure
            b="%s keep = Option.Some(%s);"%(" ".join(o),c); m="let mut keep = Option.None; "+r.choice(["{ %s };","let mut d = || { %s }; d();"])%b+" pv(dirty(2)); match keep { Option.Some(q) => { let mut z = q; pv(z()); }, Option.None => {}, };"; f=""
        else:           # everything inside a thread, w from outside
            f="fn t() -> JoinHandle<i32> { let mut w = mk(4); spawn(|| -> i32 { %s pv(%s()); w.x }) }\n"%(" ".join(o[1:]),c); m="show(t());"
        return P+f+"fn main() -> i32 { "+m+' print("end "); 0 }\n'
def bal(o):
    c=collections.Counter(re.findall(r"\b([nd]-?\d+)\b",o)); ids={k[1:] for k in c}
    return [i for i in ids if c["n"+i]!=c["d"+i]]
def sh(a):
    p=subprocess.run(a,capture_output=True,timeout=90,cwd=S); return p.returncode,p.stdout.decode("utf8","replace"),p.stderr.decode("utf8","replace")
def main():
    seed,cnt=int(sys.argv[1]),int(sys.argv[2]); nat=len(sys.argv)>3; st=collections.Counter(); bad=0
    for i in range(seed,seed+cnt):
        f=O+"e%d.ax"%i; open(f,"w",newline="\n").write(G(random.Random(i)).prog())
        rc,o,e=sh([CC,"run","--interp",f,"--std-root","std"]); er=re.findall(r"error\[(\w+)\]",o+e)
        if er:
            st[er[0]]+=1
            if er[0].startswith("AX_VERIFY") or rc not in(1,): bad+=1; print("BAD",i,er[0]); continue
            h=sh([D+"../qa1/head.exe","run","--interp",f,"--std-root","std"])
            if h[0]==0 and not bal(h[1]) and "v-" not in h[1]: bad+=1; st["REFUSED, HEAD ok"]+=1; print("REFUSED, HEAD ok",i,er[0],h[1],flush=True)
            else: os.remove(f)
            continue
        r=[("interp",rc,o)]
        if nat:
            for lv in("-O0","-O1"):
                x=f[:-3]+".exe"; b=sh([CC,"build",f,"-o",x,lv,"--std-root","std"]); r.append((lv,)+(sh([x])[:2] if b[0]==0 else (b[0],b[2]))); os.path.exists(x) and os.remove(x)
        ok=all(a[1]==0 and not bal(a[2]) and "v-" not in a[2] and len(re.findall("[nd]",a[2])) for a in r); st["ok" if ok else "BAD"]+=1
        if ok: os.remove(f)
        else: bad+=1; print("BAD",i,r,flush=True)
    print("seeds",seed,cnt,"bad",bad,dict(st))
main()
