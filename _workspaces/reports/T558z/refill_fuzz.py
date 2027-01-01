"""Random closures that refill members of captured variables, compared with an independent model (interp, -O0, -O1).
Usage, from the repository root: python _workspaces/reports/T558z/refill_fuzz.py <axiomc.exe> <work dir> <seeds> <modes>
modes: plain,if,nest (comma separated); 40 programs per seed; one program per scenario, panic caught by catch_unwind."""
import random,subprocess,sys,os
from concurrent.futures import ThreadPoolExecutor
A=os.path.abspath(sys.argv[1]);D=sys.argv[2]+'/'
H='''use std.core.panics.panic
use std.panic.catch_unwind
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); } }
fn step(r: R, at: i32) -> R { if r.x == at { panic("boom"); }; R { x: r.x + 1 } }
struct N { c: R, d: R }
struct H { a: R, n: N, b: R }
'''
PL=['h.a','h.n.c','h.n.d','h.b','g']; INIT=dict(zip(PL,(100,200,300,400,500)))
def body(ops,ind,at):
    s=''
    for o in ops:
        if o[0]=='r': s+=f'{ind}{o[1]} = step({o[1]}, {at});\n'
        elif o[0]=='i': s+=f'{ind}if {"yes" if o[1] else "no"} {{ {o[2]} = step({o[2]}, {at}); }}\n'
        else: s+=f'{ind}{{ let mut inner = || -> i32 {{\n'+body(o[1],ind+'  ',at)+f'{ind}  0 }}\n{ind}let _ = inner(); }}\n'
    return s
def flat(ops):
    for o in ops:
        if o[0]=='r': yield o[1]
        elif o[0]=='i':
            if o[1]: yield o[2]
        else: yield from flat(o[1])
def mk(rng,mode):
    clos=[]
    for _ in range(rng.randint(1,4)):
        ops=[]
        for _ in range(rng.randint(1,4)):
            p=rng.choice(PL)
            t=rng.random()
            if mode=='if' and t<.4: ops.append(('i',rng.random()<.5,p))
            elif mode=='nest' and t<.5: ops.append(('n',[('r',rng.choice(PL)) for _ in range(rng.randint(1,3))]))
            else: ops.append(('r',p))
        clos.append((ops,rng.randint(1,2)))
    seq=[p for ops,k in clos for _ in range(k) for p in flat(ops)]
    st=dict(INIT); k=rng.randint(-1,len(seq)-1); at=-1; out=''; live=set(PL)
    for i,p in enumerate(seq):
        out+=f'd{st[p]} '
        if i==k: at=st[p]; live.discard(p); break
        st[p]+=1
    for p in ['g']+PL[:4]:
        if p in live: out+=f'd{st[p]} '
    src='() -> i32 { let yes = true; let no = false; let mut h = H { a: R { x: 100 }, n: N { c: R { x: 200 }, d: R { x: 300 } }, b: R { x: 400 } }; let mut g = R { x: 500 }\n'
    for ops,n in clos:
        src+=' { let mut f = || -> i32 {\n'+body(ops,'   ',at)+'   0 }\n'+' let _ = f();'*n+' }\n'
    return src+' let z = h.a.x + h.n.c.x + h.n.d.x + h.b.x + g.x; if z == 7 { print("z"); }\n 0 }\n',out,clos,at
def one(j):
    mode,seed,i,(src,want,_,_)=j; f=f'{D}{mode}{seed}_{i}'; bad=[]
    open(f+'.ax','w').write(H+'fn s0'+src+'fn main() -> i32 { let _ = catch_unwind<i32>(s0); print("\\n"); 0 }\n')
    for m in ('interp','O0','O1'):
        e=os.path.abspath(f+'.exe'); b=['--panic','unwind','--std-root','std',f+'.ax']
        r=subprocess.run([A,'run']+b if m=='interp' else [A,'build','-'+m]+b+['-o',e],capture_output=True,text=True,timeout=300)
        if m!='interp' and r.returncode==0: r=subprocess.run([e],capture_output=True,text=True,timeout=60); os.remove(e)
        if r.returncode or r.stdout.strip()!=want.strip(): bad.append(f'{f}.ax {m} rc {r.returncode} want [{want.strip()}] got [{r.stdout.strip()}] {r.stderr.strip()[:120]}')
    if not bad: os.remove(f+'.ax')
    return bad
J=[]
for m in sys.argv[4].split(','):
    for s in range(int(sys.argv[3])):
        g=random.Random(s); J+=[(m,s,i,mk(g,m)) for i in range(40)]
n=0
with ThreadPoolExecutor(2) as ex:
    for b in ex.map(one,J):
        n+=bool(b)
        for l in b: print(l)
print(len(J),'programs',n,'wrong'); sys.exit(n>0)
