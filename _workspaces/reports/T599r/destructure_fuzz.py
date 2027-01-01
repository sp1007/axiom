# python destructure_fuzz.py <axiomc> <first seed> <count> <work dir>, from the repository root. `let P { a, .. } = h` must behave as `let a = h.a`:
# output, drop order, panics, refusals; interp, -O0, -O1. Prints DIFF, MODE or ACCEPTED-BAD lines for defects.
import random,subprocess,os,sys
from concurrent.futures import ThreadPoolExecutor
H='''use std.core.panics.panic
use std.panic.catch_unwind
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" ") } }
struct P { a: R, b: R, c: i32 }
struct N { p: P, r: R, t: (R, R) }
fn mk(n: i32) -> N { N { p: P { a: R { x: n }, b: R { x: n + 1 }, c: n }, r: R { x: n + 2 }, t: (R { x: n + 3 }, R { x: n + 4 }) } }
fn eat(r: R) { print("e"); print_int(r.x as i64); print(" ") }
fn boom(b: bool) { if b { panic("x") } }
'''
L=['p.a','p.b','r','t.0','t.1']
def pat(sel,nm,how):
    g=lambda l:nm[l]
    def P():
        s=[f'{k}: {g("p."+k)}' for k in'ab' if 'p.'+k in sel]
        return 'P { '+', '.join(s+['..'])+' }'
    parts=[]
    if any(l[0]=='p' for l in sel): parts.append('p: '+P())
    if 'r' in sel: parts.append('r: '+g('r'))
    if any(l[0]=='t' for l in sel): parts.append('t: ('+(g('t.0') if 't.0' in sel else '_')+', '+(g('t.1') if 't.1' in sel else '_')+')')
    return 'N { '+', '.join(parts+['..'])+' }'
def prog(seed):
    R=random.Random(seed); A=[];B=[]; cnt=[0]; av=set(L); ok=[True]; ids=[100]
    def e(a,b=None): A.append(a); B.append(a if b is None else b)
    def block(d,av,n):
        for _ in range(n):
            k=R.choice(['des','des','des','eat','re','if','print','boom','match','new'])
            if k in('des','match'):
                pool=[l for l in L if l in av] if R.random()<.97 else L
                if not pool: continue
                sm=R.sample(pool,R.randint(1,min(3,len(pool)))); sel=[l for l in L if l in sm]
                if any(l not in av for l in sel): ok[0]=False
                nm={}
                for l in sel: cnt[0]+=1; nm[l]=f'v{cnt[0]}'
                for l in sel: av.discard(l)
                direct='\n'.join(f'let {nm[l]} = h.{l}' for l in sel)
                if k=='des':
                    e(f'let {pat(sel,nm,0)} = h',direct)
                    for l in sel:
                        if R.random()<.4: e(f'eat({nm[l]})')
                else:
                    e(f'match h {{ {pat(sel,nm,0)} => {{',f'{{ {{ {direct}')
                    for l in sel:
                        if R.random()<.5: e(f'eat({nm[l]})')
                    if R.random()<.3: e(f'boom(z == {R.randint(0,3)})')
                    e('} }')
            elif k=='eat':
                l=R.choice(L)
                if l in av: av.discard(l); e(f'eat(h.{l})')
            elif k=='re':
                l=R.choice(L); ids[0]+=1; e(f'h.{l} = R {{ x: {ids[0]} }}'); av.add(l)
            elif k=='new' and R.random()<.5: ids[0]+=10; e(f'h = mk({ids[0]})'); av|=set(L)
            elif k=='print':
                l=R.choice(L)
                if l in av: e(f'print_int(h.{l}.x as i64)\nprint(" ")')
                else: e('print_int(h.p.c as i64)\nprint(" ")')
            elif k=='boom': e(f'boom(z == {R.randint(0,3)})')
            elif k=='if' and d<2:
                a1=set(av);a2=set(av); e(f'if z > {R.randint(0,2)} {{'); block(d+1,a1,R.randint(1,3)); e('} else {'); block(d+1,a2,R.randint(0,2)); e('}'); 
                av&=a1&a2
    block(0,av,R.randint(3,7))
    w=lambda b:H+'fn s(z: i32) -> i32 { let mut h = mk(10)\n'+'\n'.join(b)+'\n0 }\n'+''.join(f'fn s{i}() -> i32 {{ s({i}) }}\n' for i in range(4))+'fn main() -> i32 { '+'\n'.join(f'let _ = catch_unwind<i32>(s{i}); print("| ")' for i in range(4))+'; 0 }\n'
    return w(A),w(B),ok[0]
X=os.path.abspath(sys.argv[1]); D=sys.argv[4]; os.makedirs(D,exist_ok=True)
def run(src,n,m):
    f=f'{D}/{n}.ax'; open(f,'w',newline='\n').write(src); o=f'{D}/{n}.exe'
    fl=['--panic','unwind','--std-root','std',f]
    if m=='i': r=subprocess.run([X,'run']+fl,capture_output=True,text=True,timeout=60)
    else:
        r=subprocess.run([X,'build','-'+m]+fl+['-o',o],capture_output=True,text=True,timeout=60)
        if r.returncode: return 'ERR '+r.stderr[:160]
        r=subprocess.run([os.path.abspath(o)],capture_output=True,text=True,timeout=20); 
    return ('ERR '+r.stderr[:160]) if 'error[' in r.stderr else f'{r.returncode} {r.stdout}'
def one(s):
    a,b,ok=prog(s); ra=run(a,f'{s}a','i'); rb=run(b,f'{s}b','i')
    if ra.startswith('ERR') and rb.startswith('ERR'): return 'ref' if not ok else f'bothref {s} {ra[:140]!r}'
    if ra!=rb: return f'DIFF {s}\n  {ra}\n  {rb}'
    if not ok: return f'ACCEPTED-BAD {s}'
    for m in('O0','O1'):
        r=run(a,f'{s}a','O'+m[1]); 
        if r!=ra: return f'MODE {m} {s}\n  {ra}\n  {r}'
    return 'ok'
import collections
S=range(int(sys.argv[2]),int(sys.argv[2])+int(sys.argv[3]))
with ThreadPoolExecutor(4) as p: R=list(p.map(one,S))
print(collections.Counter(r.split()[0] for r in R)); print('\n'.join(r for r in R if r not in('ok','ref'))[:5000])
