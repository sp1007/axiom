# usage (repo root): python _workspaces/reports/ergonomics/lsp_dot.py <axiomc>
import tempfile,subprocess,json,os,sys,threading
src="use std.text.string.String\nuse std.text.string.string_new\nstruct P { x: i32 }\nimpl P {\n    pub fn area(self: view<Self>) -> i32 { self.x }\n}\nfn main() -> i32 {\n    let p = P { x: 1 }\n    let s = string_new()\n    %s\n    0\n}\n"
TMP=os.path.join(tempfile.mkdtemp(),'c.ax')
def go(line):
    p=subprocess.Popen([os.path.abspath(sys.argv[1]),'lsp','--std-root','std'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    threading.Timer(12,p.kill).start()
    u='file:///'+os.path.abspath(TMP).replace('\\','/')
    open(TMP,'w',newline='\n').write(src%line)
    b=b''
    for m in({'id':1,'method':'initialize','params':{'processId':None,'rootUri':None,'capabilities':{}}},{'method':'initialized','params':{}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':u,'languageId':'axiom','version':1,'text':src%line}}},{'id':2,'method':'textDocument/completion','params':{'textDocument':{'uri':u},'position':{'line':9,'character':4+len(line)}}},{'id':3,'method':'shutdown'},{'method':'exit'}):
        j=json.dumps({'jsonrpc':'2.0',**m}).encode(); b+=b'Content-Length: %d\r\n\r\n'%len(j)+j
    o,e=p.communicate(b); t=o.decode('utf8','replace')
    i=t.find('"id":2'); import re
    print(line,'rc',p.returncode,'labels',re.findall(r'"label":"([^"]*)"',t[i:] if i>=0 else '')[:40], '' if i>=0 else (t[-300:]+e.decode()[:200]))
for l in('p.','s.','s.pu'): go(l)
