import subprocess,sys,time,collections,os
from concurrent.futures import ThreadPoolExecutor
exe=os.path.abspath(sys.argv[1]); f=sys.argv[2]; T=float(sys.argv[3]); c=collections.Counter(); t=time.time()
def w(_):
    while time.time()-t<T:
        r=subprocess.run([exe,'run','--panic','unwind','--std-root','std',f],capture_output=True,text=True); c[(r.returncode,(r.stderr or r.stdout)[-90:] if r.returncode else 'ok')]+=1
with ThreadPoolExecutor(4) as p: list(p.map(w,range(4)))
print(sys.argv[1],dict(c))
