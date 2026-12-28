"""QA (T066 round 3): the layout of several foreign objects in one link, and C objects that must not be refused.

Ten C objects with alignments from 16 to 8192 in each kind of section, as compiled, stripped, joined by `ld -r` and in an archive;
uninitialized sections with unusual names; the sections that compiler flags add (debug data, notes, unwind tables, ...).
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_sysv_edge as q  # noqa: E402

# `fill<i>` returns 0 when the buffers are aligned and hold their initial values, then fills them; `check<i>` finds overlaps.
AL = '''#define N %d
typedef unsigned long U;
char s%d_small = 3; static char pad[%d];
__attribute__((aligned(N))) static char zero[N+5];
__attribute__((aligned(N))) static char data[N+3] = {1};
__attribute__((aligned(N))) static const char ro[24] = {1, 2};
__attribute__((aligned(N), noinline)) static long code(void) { return 1; }
static long bad(const volatile void *p) { return ((U)p & (N - 1)) != 0; }
long fill%d(void) { char *volatile z = zero; char *volatile d = data; char*volatile p=pad; long b = bad(z) + 2*bad(d) + 4*bad(ro) + 8*bad((void*)code);
  for (long i=0;i<sizeof pad;i++) { b += 100*(p[i]!=0); p[i]=%d; }
  for (long i=0;i<sizeof zero;i++) { b += 100*(z[i]!=0); z[i]=%d; }
  for (long i=0;i<sizeof data;i++) { b += 10000*(d[i]!=(i==0)); d[i]=%d; } return b; }
long check%d(void) { char *volatile z = zero; char *volatile d = data; char*volatile p=pad; long b=0;
  for (long i=0;i<sizeof pad;i++) b += p[i]!=%d; for (long i=0;i<sizeof zero;i++) b += z[i]!=%d; for (long i=0;i<sizeof data;i++) b += d[i]!=%d; return b*1000000 + (s%d_small!=3); }
'''
ALIGNS = [16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192]
NOBITS = ''' .text
 .globl get
get: lea b1(%rip),%rax
 lea b2(%rip),%rcx
 lea b3(%rip),%rdx
 mov $5000,%esi
 xor %edi,%edi
1: movb $1,-1(%rax,%rsi)
 add -1(%rcx,%rsi),%dil
 add -1(%rdx,%rsi),%dil
 dec %rsi
 jnz 1b
 movzbl %dil,%eax
 add d0(%rip),%rax
 ret
 .section .bss.one,"aw",@nobits
b1: .skip 5000
 .section mybss,"aw",@nobits
b2: .skip 5000
 .section .bss.three,"aw",@nobits
b3: .skip 5000
 .data
d0: .quad 42
'''
MIXED = ''' .text
 .globl get2
get2: movb $1,x2(%rip)
 mov y2(%rip),%rax
 ret
 .section mybss,"aw",@progbits
y2: .quad 9
 .section .data.q,"aw",@nobits
x2: .skip 100
'''
# 6 (names) + 441 (switch) + 4999 + 5 + 5
NORM = '''extern void pr(long); static int tbl[5000]; static const char *names[] = {"a","bb","ccc"}; double k = 2.5; 
__attribute__((noinline)) long sw(long x){ switch(x){case 0:return 3;case 1:return 9;case 2:return 27;case 3:return 81;case 4:return 243;case 5:return 1;case 6: return 77;} return 0; }
static inline __attribute__((noinline)) long h(const char*s){long n=0; while(*s++) n++; return n;}
__attribute__((weak)) long wk(void){ return 5; }
long get(void){ long r=0; for(int i=0;i<5000;i++) tbl[i]+=i; for(int i=0;i<3;i++) r+=h(names[i]); for(int i=0;i<7;i++) r+=sw(i); return r + tbl[4999] + (long)(k*2) + wk(); }
'''
FLAGS = [["-O1", "-g"], ["-O1", "-g", "-gz", "-ffunction-sections", "-fdata-sections"], ["-O2", "-fPIC", "-fcf-protection=full"],
         ["-O1", "-funwind-tables", "-fexceptions", "-fstack-size-section", "-faddrsig"], ["-O0", "-fpatchable-function-entry=4", "-mretpoline"]]


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "qa_foreign_layout")
    os.makedirs(out, exist_ok=True)
    bad = []

    def path(name):
        return os.path.join(out, name)

    def must(cmd):
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            sys.stderr.write("FAIL: %s\n%s\n" % (cmd, r.stdout.decode("utf-8", "replace")))
            sys.exit(1)

    def cc(src, text, obj, *flags):
        q.write(path(src), text)
        extra = ["-ffreestanding", "-fno-stack-protector"] if src.endswith(".c") else []
        must(["clang", "--target=x86_64-linux-gnu", "-c", "-w"] + extra + list(flags) + [path(src), "-o", path(obj)])

    def binutils(tool, args, files):
        must((["wsl.exe", "--exec"] if os.name == "nt" else []) + [tool] + args + [q.to_wsl(path(f)) for f in files])

    def link(name, fns, objs, want, opts=("-O0", "-O1")):
        q.write(path(name + ".ax"), "module m\nextern \"C\" { fn pr(x: i64); %s }\nfn main() -> i32 { unsafe { %s }; 0 }\n"
                % (" ".join("fn %s() -> i64;" % f for f in fns), " ".join("pr(%s());" % f for f in fns)))
        for opt in opts:
            r = subprocess.run([compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux", opt, path(name + ".ax"),
                                path("pr.o")] + [path(o) for o in objs] + ["-o", path(name)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if r.returncode != 0:
                bad.append("%s %s: build: %s" % (name, opt, r.stdout.decode("utf-8", "replace")[:400]))
                continue
            w = subprocess.run((["wsl.exe", "--exec"] if os.name == "nt" else []) + [q.to_wsl(path(name))], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL)
            if w.returncode != 0 or w.stdout != want.encode():
                bad.append("%s %s: exit %d, got %r, want %r" % (name, opt, w.returncode, w.stdout[:200], want))

    q.write(path("pr.c"), q.PR)
    q.clang(path("pr.c"), path("pr.o"))
    objs, stripped = [], []
    for i, n in enumerate(ALIGNS):
        obj, small = "al%d.o" % n, "al%ds.o" % n
        cc("al%d.c" % n, AL % (n, i, 7 + i * 13, i, i + 1, i + 1, i + 1, i, i + 1, i + 1, i + 1, i), obj, "-O1",
           "-fPIC" if i % 2 else "-fno-pic", "-fdata-sections" if i % 3 == 0 else "-fno-data-sections")
        binutils("objcopy", ["--strip-unneeded"], [obj, small])
        objs.append(obj)
        stripped.append(small)
    if os.path.exists(path("libal.a")):
        os.remove(path("libal.a"))
    binutils("ar", ["rcs"], ["libal.a"] + stripped)
    binutils("ld", ["-r", "-o"], ["joined.o"] + objs)
    fns = ["fill%d" % i for i in range(10)] + ["check%d" % i for i in range(10)]
    for name, inputs in (("up", objs), ("down", objs[::-1]), ("stripped", stripped[::2] + stripped[1::2]), ("joined", ["joined.o"]), ("archive", ["libal.a"])):
        link(name, fns, inputs, "0 " * 20)
    link("some_members", ["fill9", "fill2", "check9", "check2"], ["libal.a"], "0 " * 4)

    cc("n1.s", NOBITS, "n1.o")
    cc("n2.s", MIXED, "n2.o")
    link("nobits", ["get", "get2"], ["n1.o", "n2.o"], "42 9 ")
    link("nobits_rev", ["get", "get2"], ["n2.o", "n1.o"], "42 9 ")
    for i, flags in enumerate(FLAGS):
        cc("normal.c", NORM, "normal%d.o" % i, *flags)
        link("normal%d" % i, ["get"], ["normal%d.o" % i], "5456 ", ("-O1",))
    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS qa_foreign_layout")


if __name__ == "__main__":
    main()
