"""Independent x64 unwind checker: parses .pdata/.xdata, disassembles prologues with objdump, simulates the prologue
instruction by instruction and applies the documented unwind algorithm at every instruction boundary."""
import struct, subprocess, sys, re, collections
G=['rax','rcx','rdx','rbx','rsp','rbp','rsi','rdi']+['r%d'%i for i in range(8,16)]
NONVOL={'rbx','rsi','rdi','r12','r13','r14','r15'}
def pe(p):
    d=open(p,'rb').read(); o=struct.unpack_from('<I',d,60)[0]; n=struct.unpack_from('<H',d,o+6)[0]; so=struct.unpack_from('<H',d,o+20)[0]
    base=struct.unpack_from('<Q',d,o+24+24)[0]; ex=struct.unpack_from('<II',d,o+24+112+24); secs=[]
    for i in range(n):
        q=o+24+so+40*i; vs,va,rs,rp=struct.unpack_from('<IIII',d,q+8); secs.append((va,max(vs,rs),rp,d[q:q+8]))
    def at(rva,n):
        for va,sz,rp,_ in secs:
            if va<=rva<va+sz: return d[rp+rva-va:rp+rva-va+n]
        raise Exception(hex(rva))
    return base,ex,at
def info(at,u):
    b=at(u,4); assert b[0]&7==1; flags=b[0]>>3; n=b[2]; c=at(u+4,2*n); codes=[]; i=0
    while i<n:
        off,x=c[2*i],c[2*i+1]; op,inf=x&15,x>>4; w=lambda k: struct.unpack_from('<H',c,2*(i+k))[0]
        if op==0: codes.append((off,'push',G[inf],0)); i+=1
        elif op==1 and inf==0: codes.append((off,'alloc',None,w(1)*8)); i+=2
        elif op==1: codes.append((off,'allocfar',None,w(1)|w(2)<<16)); i+=3
        elif op==2: codes.append((off,'alloc',None,inf*8+8)); i+=1
        elif op==3: codes.append((off,'setfp',None,0)); i+=1
        elif op==4: codes.append((off,'save',G[inf],w(1)*8)); i+=2
        elif op==5: codes.append((off,'save',G[inf],w(1)|w(2)<<16)); i+=3
        elif op==8: codes.append((off,'xmm','xmm%d'%inf,w(1)*16)); i+=2
        elif op==9: codes.append((off,'xmm','xmm%d'%inf,w(1)|w(2)<<16)); i+=3
        else: raise Exception('op %d'%op)
    assert [c[0] for c in codes]==sorted([c[0] for c in codes],reverse=True),'order'
    return flags,b[1],(G[b[3]&15] if b[3]&15 else None),(b[3]>>4)*16,codes
num=lambda s:int(s,16) if 'x' in s else int(s)
def check(path,verbose=False,only_end=False):
    base,ex,at=pe(path); td=at(ex[0],ex[1]); fns=[struct.unpack_from('<III',td,k) for k in range(0,ex[1]//12*12,12)]
    assert all(fns[i][1]<=fns[i+1][0] for i in range(len(fns)-1)),'pdata not sorted'
    import os
    raw=path+'.txt.bin'; lo=fns[0][0]; hi=max(f[1] for f in fns); open(raw,'wb').write(at(lo,hi-lo))
    S=['.text','.org 0']
    for f in fns: S.append('f%x: .incbin "%s",%d,%d'%(f[0],os.path.basename(raw),f[0]-lo,f[1]-f[0])); S.append('.org %d'%0 if 0 else '.space 0')
    # keep addresses: gaps are filled from the file too
    S=['.text']; pos=lo
    for f in fns:
        if f[0]>pos: S.append('g%x: .incbin "%s",%d,%d'%(pos,os.path.basename(raw),pos-lo,f[0]-pos))
        S.append('f%x: .incbin "%s",%d,%d'%(f[0],os.path.basename(raw),f[0]-lo,f[1]-f[0])); pos=f[1]
    open(path+'.s','w').write('\n'.join(S)+'\n'); wd=os.path.dirname(os.path.abspath(path))
    subprocess.run(['as',os.path.basename(path)+'.s','-o',os.path.basename(path)+'.o'],check=True,cwd=wd)
    txt=subprocess.run(['objdump','-d','-w','-M','intel',path+'.o'],capture_output=True,text=True).stdout; base=-lo
    for x in ('.txt.bin','.s','.o'): os.remove(path+x)
    dis=[]
    for l in txt.splitlines():
        p=l.split('\t')
        if len(p)>=3 and p[0].endswith(':'): dis.append((int(p[0][:-1],16)-base,len(p[1].split()),p[2].strip()))
    idx={a:i for i,(a,_,_) in enumerate(dis)}
    st=collections.Counter(); errs=[]; covered=[(a,b) for a,b,_ in fns]
    for beg,end,u in fns:
        fl,ps,fr,fo,codes=info(at,u)
        # real state relative to entry RSP (entry rsp = 0, return address at 0)
        rsp,rbp,rax,al=0,None,0,0; saved={}; states=[]; i=idx[beg]; steps=0; extra=0
        if ps==0: st['noprolog']+=1
        flagz=None; align=0
        while dis[i][0]<beg+ps:
            a,n,t=dis[i]; steps+=1
            if steps>200000: errs.append((hex(beg),'loop')); break
            t=re.sub(r'\s+',' ',t.split('#')[0].strip()); jumped=False
            if m:=re.match(r'push (\w+)$',t): rsp-=8; saved[m[1]]=rsp
            elif t=='mov rbp,rsp': rbp=rsp
            elif m:=re.match(r'and rsp,(0x\w+)$',t):
                v=num(m[1]); k=(1<<64)-v if v>1<<63 else v; k=(1<<32)-v if v<1<<32 and v>1<<31 else k; align=k; rsp=-((-rsp+k-1)//k*k)
            elif m:=re.match(r'sub rsp,(0x\w+|\d+)$',t): rsp-=num(m[1])
            elif t=='sub rsp,rax': rsp-=rax
            elif m:=re.match(r'mov(?:abs)? (?:rax|eax),(0x\w+|\d+)$',t): rax=num(m[1])
            elif m:=re.match(r'sub rax,(0x\w+|\d+)$',t): rax-=num(m[1])
            elif m:=re.match(r'cmp rax,(0x\w+|\d+)$',t): flagz=rax>num(m[1])
            elif m:=re.match(r'ja (?:0x)?([0-9a-f]+)',t):
                if flagz: i=idx[int(m[1],16)-base]; jumped=True
            elif m:=re.match(r'movaps XMMWORD PTR \[rbp([-+]0x\w+)\],(xmm\d+)$',t): saved[m[2]]=rbp+int(m[1],16)
            elif re.match(r'test DWORD PTR \[rsp\],eax$',t) or t=='endbr64': pass
            else: errs.append((hex(beg),'unmodelled prologue insn '+t)); break
            if not jumped: i+=1
            if steps<60 or dis[i][0]>=beg+ps: states.append((dis[i][0]-beg,rsp,rbp,dict(saved)))
        states.append((ps+1,rsp,rbp,dict(saved)))
        want=NONVOL|{'rbp'}|{'xmm%d'%k for k in range(6,16)}
        for pos,(off,s,bp,sv) in enumerate(states):
            last=pos==len(states)-1
            r=s; est=s; rec={}
            appl=[c for c in codes if off>ps or c[0]<=off]
            if fr and (off>=ps or any(c[1]=='setfp' for c in appl)): est=(bp-fo)
            for _,op,reg,arg in appl:
                if op=='push': rec[reg]=r; r+=8
                elif op.startswith('alloc'): r+=arg
                elif op=='setfp': r=bp-fo
                elif op=='xmm' or op=='save': rec[reg]=est+arg
            bad=[]
            if r!=0: bad.append('return address at %+d'%r)
            for g,v in sv.items():
                if rec.get(g)!=v: bad.append('%s real %s rec %s'%(g,v,rec.get(g)))
            for g in rec:
                if g not in sv: bad.append('phantom '+g)
            if bad:
                errs.append((hex(beg),'END' if last else 'mid-prologue +%d'%off,'frame %d'%-s,bad[:3]))
        # body: any write to a callee-saved xmm not saved
        body=[]; j=i
        while j<len(dis) and dis[j][0]<end:
            m=re.match(r'\S+ (xmm(?:[6-9]|1[0-5])),',re.sub(r'\s+',' ',dis[j][2]))
            if m and m[1] not in saved: errs.append((hex(beg),'writes unsaved '+m[1])); break
            j+=1
        nx=sum(k.startswith('xmm') for k in saved); ng=len(saved)-nx
        st['fn']+=1; st['xmm%d_gpr%d'%(nx,ng)]+=1
        if align: st['realigned']+=1
        if -rsp>4096+100: st['>page']+=1
        if -rsp>524288: st['>512K']+=1
        for c in codes: st['op_'+c[1]]+=1
        if verbose: print(hex(beg),'frame',-rsp,'align',align,'fo',fo,'nx',nx,'ng',ng,codes)
    return st,errs
if __name__=='__main__':
    for p in sys.argv[1:]:
        if p=='-v': continue
        st,e=check(p,'-v' in sys.argv); print(p.split('/')[-1].split('\\')[-1],dict(sorted(st.items())))
        k=collections.Counter((x[1].split(' +')[0].split(' xmm')[0]) for x in e); print('  ERR',dict(k))
        for x in e[:6]: print('   ',x)
