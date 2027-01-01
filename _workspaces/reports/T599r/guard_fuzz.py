# python guard_fuzz.py <axiomc> <first seed> <count> <work dir>, from the repository root.
# `match s` reads a drop-free `s` once: a guard that writes `s` changes neither the arm taken nor its bindings.
# The expected text comes from a small model in this file; interp, -O0, -O1.
import collections, os, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

H = '''struct P { a: i64, b: i64 }
enum E { A(P), B(P, i64), C, D(i64) }
struct S { e: E, k: i64 }
fn set(x: mut_view<E>, v: E) -> bool { *x = v; false }
'''


def val(r):
    k = r.choice("ABCD")
    return (k,) + tuple(r.randint(1, 9) for _ in range({"A": 2, "B": 3, "C": 0, "D": 1}[k]))


def lit(v):
    k, n = v[0], v[1:]
    return {"A": lambda: "E.A(P { a: %d, b: %d })" % n, "B": lambda: "E.B(P { a: %d, b: %d }, %d)" % n,
            "C": lambda: "E.C", "D": lambda: "E.D(%d)" % n}[k]()


def func(r, i):
    ctx = r.choice(["local", "field", "param", "closure"])
    x = {"local": "x", "field": "s.e", "param": "*q", "closure": "x"}[ctx]
    start, now, out, done, arms = val(r), None, "", False, []
    now = start
    kinds = [r.choice("ABCD") for _ in range(r.randint(1, 5))] + list(r.sample("ABCD", 4))
    for j, k in enumerate(kinds):
        last = j >= len(kinds) - 4
        pats = {"A": [("E.A(P { a, .. })", lambda v: v[1], "a"), ("E.A(P { b, .. })", lambda v: v[2], "b"), ("E.A(_)", lambda v: 7, "7")],
                "B": [("E.B(P { a, .. }, n)", lambda v: v[1] * 10 + v[3], "a * 10 + n"), ("E.B(P { b, .. }, _)", lambda v: v[2], "b")],
                "C": [("E.C", lambda v: 5, "5")], "D": [("E.D(n)", lambda v: n_(v), "n")]}[k]
        pat, f, body = r.choice(pats)
        g, res, new = "", True, None
        if not last:
            new = val(r) if r.random() < .8 else None
            res = r.random() < .25
            t = "true" if res else "false"
            tgt = x
            if new is None:
                g = f" if z{'==' if res else '!='}0"
            elif r.random() < .5 and ctx != "closure":
                g = f" if {{ set(mut_view({tgt}), {lit(new)}); {t} }}"
            else:
                g = f" if {{ {tgt} = {lit(new)}; {t} }}"
        arms.append(f"{pat}{g} => {body}")
        if not done and k == start[0]:
            if new is not None:
                now = new
            if res:
                out, done = str(f(start)), True
    m = f"let r = match {x} {{ " + ", ".join(arms) + " }"
    show = f"print_int(r); print(\":\"); print_int(match {x} {{ E.A(P {{ a, b }}) => 100 + a * 10 + b, E.B(P {{ a, b }}, n) => 2000 + a * 100 + b * 10 + n, E.C => 3, E.D(n) => 40 + n }}); print(\" \")"
    n = now[1:]
    end = {"A": lambda: 100 + n[0] * 10 + n[1], "B": lambda: 2000 + n[0] * 100 + n[1] * 10 + n[2], "C": lambda: 3, "D": lambda: 40 + n[0]}[now[0]]()
    want = f"{out}:{end} "
    if ctx == "local":
        return f"fn run_{i}(z: i32) {{ let mut x = {lit(start)}\n{m}\n{show} }}\n", f"run_{i}(0)", want
    if ctx == "field":
        return f"fn run_{i}(z: i32) {{ let mut s = S {{ e: {lit(start)}, k: 1 }}\n{m}\n{show} }}\n", f"run_{i}(0)", want
    if ctx == "param":
        return f"fn run_{i}(z: i32, q: mut_view<E>) {{ {m}\n{show} }}\n", f"{{ let mut y{i} = {lit(start)}; run_{i}(0, mut_view(y{i})) }}", want
    return f"fn run_{i}(z: i32) {{ let mut x = {lit(start)}\nlet mut f = || {{ {m}\n{show} }}\nf() }}\n", f"run_{i}(0)", want


def n_(v):
    return v[1]


X, D = os.path.abspath(sys.argv[1]), sys.argv[4]
os.makedirs(D, exist_ok=True)


def one(seed):
    r = random.Random(seed)
    fs = [func(r, i) for i in range(8)]
    src = H + "".join(f[0] for f in fs) + "fn main() {\n" + "\n".join(f[1] for f in fs) + "\n}\n"
    want = "".join(f[2] for f in fs)
    p = f"{D}/{seed}.ax"
    open(p, "w", newline="\n").write(src)
    bad = []
    for m in ("run", "-O0", "-O1"):
        exe = os.path.abspath(f"{D}/{seed}.exe")
        q = subprocess.run([X, "run", "--std-root", "std", p] if m == "run" else [X, "build", m, "--std-root", "std", p, "-o", exe], capture_output=True, text=True, timeout=90)
        if "error[" in q.stderr:
            return f"REFUSED {seed} " + " ".join(q.stderr.split())[:170]
        if m != "run":
            q = subprocess.run([exe], capture_output=True, text=True, timeout=20)
        if q.stdout != want or q.returncode:
            bad.append(f"WRONG {seed} {m} rc {q.returncode}\n  got  {q.stdout}\n  want {want}")
    return bad[0] if bad else "ok"


with ThreadPoolExecutor(2) as ex:
    res = list(ex.map(one, range(int(sys.argv[2]), int(sys.argv[2]) + int(sys.argv[3]))))
print(collections.Counter(x.split()[0] for x in res))
for x in [x for x in res if x != "ok"][:6]:
    print(x)
