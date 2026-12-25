# Random closure bodies with an independent may-be-empty model. fuzz.py seed count
import random,sys,os,subprocess
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import run as R_
from mkp import P
PL=['w','a','h.v','h.u']            # places; 'H' = whole h given away
class G:
    def __init__(s,r): s.r=r; s.n=0; s.exits=[]; s.loops=[]; s.id=100; s.syn=False
    def c(s):
        r=s.r; return r.choice(["k > %d"%r.randint(0,3),"k == %d"%r.randint(0,3),"k < %d"%r.randint(1,4)])
    def mk(s): s.n+=1; return "mk(k * 10 + %d + (next(ctr)))"%s.n
    def full(s,p,st): return not (p in st or (p[0]=='h' and 'H' in st))
    def stmt(s,st,d):
        """returns (text, new state or None when control does not go on)"""
        r=s.r; x=r.random()
        if d<=0 or x<0.62:
            x=r.random(); p=r.choice(PL); s.id+=1
            if x<0.42:
                if s.full(p,st):
                    f=r.choice(["eat(%s);","let z%d = %%s;"%s.id,"drop(%s);","pv(%s.take());","{ let q = S { f: 1, u: %s }; pv(q.u.x); };","let y%d = Option.Some(%%s);"%s.id,"let t%d = (3, %%s);"%s.id,"let g%d = || eat(%%s); g%d();"%(s.id,s.id)])
                    if '|| eat' in f and p[0]=='h' and not (s.full('h.v',st) and s.full('h.u',st)): f='let z%d = %%s;'%s.id
                    if f.startswith("drop(") or (("eat(") in f and "." not in p): s.syn=False
                    return f%p, (st|{'H'}) if '|| eat' in f and p[0]=='h' else st|{p}
            elif x<0.5:
                if s.full('h.v',st) and s.full('h.u',st): return "let hh%d = h;"%s.id, st|{'H'}
            elif x<0.85:
                e=sorted(q for q in PL if not s.full(q,st))
                if e and r.random()<0.85: p=r.choice(e)
                if p[0]=='h' and ('H' in st or r.random()<0.15): return "h = H { v: %s, u: %s, k: 1 };"%(s.mk(),s.mk()), st-{'H','h.v','h.u'}
                return "%s = %s;"%(p,s.mk()), st-{p}
            if s.full(p,st): return r.choice(["pv(%s.x);","pv(look(view(%s)));"])%p, st
            return "s = s + 1;", st
        if x<0.80:
            a,sa=s.block(st,d-1); ex=list(s.exits); lp=[list(q) for q in s.loops]; b,sb=s.block(st,d-1)
            t="if %s { %s } else { %s };"%(s.c(),a,b)
            if r.random()<0.4 and sa is not None: t="if %s { %s };"%(s.c(),a); sb=st; s.exits=ex; s.loops[:]=lp
            return t,s.join(sa,sb)
        if x<0.88:
            o=[s.block(st,d-1) for _ in range(3)]
            t="match k { 0 => { %s }, n if n > %d => { %s }, _ => { %s } };"%(o[0][0],r.randint(1,2),o[1][0],o[2][0])
            j=None
            for q in o: j=s.join(j,q[1])
            return t,j
        if x<0.95:
            for _ in range(12):
                ids,ex=s.id,list(s.exits); s.loops.append([]); s.id+=1; v="i%d"%s.id
                b,sb=s.block(st,d-1); back=s.join(sb,None); ls=s.loops.pop(); out=st
                for k,q in ls:
                    if k=='c': back=s.join(back,q)
                    else: out=out|q
                if back is None or back<=st:
                    return "let mut %s = 0; while %s < %s { %s = %s + 1; %s };"%(v,v,r.choice(["k","2","1"]),v,v,b),out
                s.exits=ex
            return "s = s + 2;",st
        if s.loops and r.random()<0.6:
            k=r.choice('cb'); s.loops[-1].append((k,st)); return {'c':'continue;','b':'break;'}[k],None
        s.exits.append(st); return "return s;",None
    def join(s,a,b): return b if a is None else a if b is None else a|b
    def block(s,st,d):
        o=[]
        for _ in range(s.r.randint(1,4)):
            t,st=s.stmt(st,d); o.append(t)
            if st is None: break
        return " ".join(o),st
def gen(seed):
    g=G(random.Random(seed)); b,st=g.block(frozenset(),3)
    if st is not None: g.exits.append(st)
    bad=frozenset().union(*g.exits) if g.exits else frozenset()
    if st is None:
        if not b.endswith('return s;'): return None
        b=b[:-9]
    n=[0]
    import re
    def rep(m): n[0]+=1; return m.group(1)+" + %d * c)"%0
    # unique ids: a running counter passed through a captured i32
    b=b.replace("(next(ctr))","tick(mut_view(ctr))")
    def prog(ks):
        return P+"impl R { fn take(self: R) -> i32 { self.x } }\nfn tick(c: mut_view<i32>) -> i32 { *c = *c + 100; *c }\nfn main() -> i32 {\n    let mut ctr = 1000;\n    let mut w = mk(1); let mut a = mk(2); let mut h = H { v: mk(3), u: mk(4), k: 0 };\n    let mut c = |k: i32| -> i32 { let mut s = 0; "+b+(" s" if st is not None else " s")+" };\n"+"".join("    pv(c(%d));\n"%k for k in ks)+"    print(\"end \");\n    0\n}\n"
    return prog,(bad or (frozenset(['syn']) if g.syn else bad)),b
if __name__=="__main__":
    s0,cnt=int(sys.argv[1]),int(sys.argv[2]); D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"fz"); os.makedirs(D,exist_ok=True)
    st={'multi':0,'once':0}; bads=0
    for sd in range(s0,s0+cnt):
        g=gen(sd)
        if g is None: continue
        prog,bad,b=g
        def w(nm,t):
            f=os.path.join(D,nm); open(f,'w',encoding='utf8',newline='\n').write(t); return f
        def judge(f,tag):
            r=R_.prog(f); outs=[r[k] for k in('interp','-O0','-O1')]
            if r['check'][0]!=0: print(sd,tag,"FALSE-REFUSAL",R_.errs(r['check'][1]+r['check'][2]),bad); return 1
            if any(x[0]!=0 for x in outs) or len({x[1] for x in outs})!=1 or any(R_.bal(x[1]) for x in outs):
                print(sd,tag,"UNSOUND",[(x[0],x[1][:80],(x[2] or '')[:160],R_.bal(x[1]) if x[0]!='BUILD' else None) for x in outs]); return 1
            return 0
        if not bad:
            st['multi']+=1; x=judge(w("m%d.ax"%sd,prog([0,1,2,3,2,1,4])),"multi")
        else:
            st['once']+=1; x=judge(w("o%d.ax"%sd,prog([sd%4])),"once"); f=w("t%d.ax"%sd,prog([0,3]))
            c=R_.sh([R_.C,"check",f,"--std-root","std"])
            if c[0]==0: 
                if bad!=frozenset(['syn']): print(sd,"MISSED second call",bad); x=1
            elif 'used up' not in c[1]+c[2]: print(sd,"OTHER ERROR",R_.errs(c[1]+c[2])); x=1
        bads+=x; sys.stdout.flush()
    print("DONE",s0,cnt,st,"findings",bads)
