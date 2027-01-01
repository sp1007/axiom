"""Which compiler sources are in axiomc? Run from the root: python measure.py <bundle of axiomc .ax>

A file is in when its module is listed in FULL_MODULES (gen_driver_tests.py) or more than half of its functions are
in the bundle. Then: functions inside that nothing names, and the rest by the phase of the task that added the file.
"""
import collections
import re
import subprocess
import sys
fs=subprocess.run(['git','ls-files','compiler/*.ax'],capture_output=True,text=True).stdout.split()
src={f:open(f,encoding='utf8').read() for f in fs}
def mod(f):
    m=f[:-3].replace('/','.'); return m[:-4] if m.endswith('.mod') else m
M=collections.defaultdict(list)
for f in fs: M[mod(f)].append(f)
def strip(s): return re.sub(r'"(?:\\.|[^"\\\n])*"','""',re.sub(r'//[^\n]*','',s))
code={f:strip(s) for f,s in src.items()}
def deps(f):
    out=set()
    for u in re.findall(r'(?m)^\s*(?:pub )?use (compiler[\w.]*)',code[f]):
        p=u.split('.')
        while p and '.'.join(p) not in M: p.pop()
        if p: out.add('.'.join(p))
    return out
root=[f for f in fs if re.search(r'(?m)^(pub )?fn main\(',code[f])]
print('files with main:',root)
g_=open('tests/selfhost/driver/gen_driver_tests.py',encoding='utf8').read()
k=g_.index('FULL_MODULES'); blk=g_[k:g_.index('\n]',k)]
seen=set(re.findall(r'\("(compiler[\w.]*)", *"compiler"\)',blk)); print('modules in list',len(seen), 'unknown',[m for m in seen if m not in M][:5])
bdefs=set(re.findall(r'\bfn (\w+)',open(sys.argv[1],encoding='utf8',errors='replace').read()))
for f in fs:
    n=set(re.findall(r'(?m)^(?:pub )?(?:unsafe )?fn (\w+)',code[f]))
    if n and len(n&bdefs)*2>len(n): seen.add('F:'+f)
ln=lambda f:src[f].count('\n')
R=[f for f in fs if mod(f) in seen or 'F:'+f in seen]; U=[f for f in fs if not(mod(f) in seen or 'F:'+f in seen)]
print('all',sum(map(ln,fs)),'reached by use',sum(map(ln,R)),'not',sum(map(ln,U)),len(U),'files')
# functions in reached code that no reached code names
words=collections.Counter()
bun=open(sys.argv[1],encoding='utf8',errors='replace').read()
words.update(re.findall(r'\b[A-Za-z_]\w*\b',strip(bun)))
dead=collections.Counter();dl=collections.Counter();total=0
for f in R:
    s=code[f]; L=s.split('\n')
    i=0
    while i<len(L):
        m=re.match(r'(?:pub )?(?:unsafe )?fn (\w+)',L[i])
        if m:
            j=i
            while j<len(L) and not L[j].startswith('}'): j+=1
            total+=j-i+1
            if words[m[1]]==1 and m[1]!='main':
                k='/'.join(f.split('/')[:3]); dead[k]+=1; dl[k]+=j-i+1
            i=j
        i+=1
print('functions of reached modules named nowhere else:',sum(dead.values()),'lines',sum(dl.values()),'of',total)
for k,v in dl.most_common(12): print('  ',k,v)
g=collections.Counter()
for f in U: g['/'.join(f.split('/')[:3]) if f.split('/')[1] in('opt','driver','target','build','abi','link','obj') else '/'.join(f.split('/')[:2])]+=ln(f)
for k,v in g.most_common(0): print(f'{v:7} {k}')

tasks={}
for t in subprocess.run(['git','ls-files','_workspaces/tasks'],capture_output=True,text=True).stdout.split('\n'):
    if t.endswith('.md'):
        x=open(t,encoding='utf8').read(); i=re.search(r'(?m)^id: (\S+)',x); q=re.search(r'(?m)^status: (\S+)',x); ph=re.search(r'(?m)^phase: (P\d+)',x)
        if i: tasks[i[1]]=(q[1],ph[1] if ph else '?')
log=subprocess.run(['git','log','--format=@%s','--name-only','--diff-filter=A','--','compiler'],capture_output=True,text=True,encoding='utf8').stdout
first={};cur=''
for l in log.split('\n'):
    if l.startswith('@'): cur=(re.match(r'@(T\d+[a-z]?)',l) or [0,'?'])[1]
    elif l: first[l]=cur
ph=collections.defaultdict(lambda:[0,set()]); 
for f in U:
    t=first.get(f,'?'); st,p=tasks.get(t,('?','?')); ph[(p,st)][0]+=ln(f); ph[(p,st)][1].add(t)
print('NOT IN COMPILER BY PHASE OF THE TASK THAT ADDED THE FILE')
for k,v in sorted(ph.items(),key=lambda x:-x[1][0]): print(k,v[0],' '.join(sorted(v[1])))

cat=collections.OrderedDict([('optimiser',r'compiler/opt/'),('other targets',r'compiler/(target|abi)/(aarch64|riscv64|wasm32|aapcs64)'),('incremental/parallel/query',r'compiler/(query|incremental|parallel|artifact)'),('tools',r'compiler/(fmt|lsp|refactor|docgen|test_runner|ai_query|diag)|compiler/driver/(fmt|lsp|test|doc|refactor|query)_cmd'),('packages and build',r'compiler/(pkg|build|sdk|component)|compiler/driver/(workspace|sdk|trust|pkg|registry)_cmd'),('abi, link, rest',r'.')])
c2=collections.Counter();n2=collections.Counter();rest=[]
for f in U:
    for k,r in cat.items():
        if re.match(r,f): c2[k]+=ln(f);n2[k]+=1; rest+=[(ln(f),f)] if k.startswith('abi') else []; break
for k,v in c2.most_common(): print(v,n2[k],'files',k)
print(sorted(rest)[::-1])
