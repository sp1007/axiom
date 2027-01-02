# Everyday snippets, written as a newcomer or an AI would write them without reading the specs.
# usage (repo root): python _workspaces/reports/ergonomics/run.py <axiomc> <empty work dir>
import subprocess,os,re,sys,concurrent.futures as c
X=os.path.abspath(sys.argv[1]); STD=os.path.abspath('std'); os.makedirs(sys.argv[2],exist_ok=True); os.chdir(sys.argv[2])
M=lambda b:'fn main() -> i32 {\n'+b+'\n}\n'
P='struct P { x: i32, y: i32 }\n'
T={
'println_str':'use std.io.println\n'+M('println("hi")\n0'),
'println_noimport':M('println("hi")\n0'),
'println_int':'use std.io.println\n'+M('println(42)\n0'),
'fstring':'use std.io.println\n'+M('let n = 3\nprintln(f"n = {n}")\n0'),
'fstring_field':'use std.io.println\n'+P+M('let p = P { x: 1, y: 2 }\nprintln(f"{p.x} {p.y + 1}")\n0'),
'print_struct':P+M('let p = P { x: 1, y: 2 }\nprintln(p)\np.x'),
'print_array':M('println([1, 2, 3])\n0'),
'print_tuple':M('println((1, "a", true))\n0'),
'print_option':M('println(Some(3))\n0'),
'print_enum':'enum C { Red, Size(i32) }\n'+M('println(C.Size(3))\n0'),
'print_many':M('let n = 3\nprintln("n =", n, 2.5, true)\n0'),
'print_generic':'fn show<T>(x: T) { println(x) }\n'+M('show(3)\nshow("a")\n0'),
'format_fn':'use std.io.println\n'+M('let n = 3\nprintln("n = {}", n)\n0'),
'main_void':'fn main() { let a = 1 }\n',
'noimport_option':'fn f(a: i32) -> Option<i32> { if a > 0 { Some(a) } else { None } }\n'+M('match f(3) { Some(x) => x, None => 0 }'),
'noimport_result':'fn f(a: i32) -> Result<i32, str> { if a > 0 { Ok(a) } else { Err("neg") } }\n'+M('match f(3) { Ok(x) => x, Err(e) => 1 }'),
'question':'use std.core.result.Result\nfn f(a: i32) -> Result<i32, str> { if a > 0 { Result.Ok(a) } else { Result.Err("neg") } }\nfn g() -> Result<i32, str> { let a = f(1)?\nResult.Ok(a + f(2)?) }\n'+M('match g() { Result.Ok(x) => x, Result.Err(e) => 1 }'),
'unwrap_or':'use std.core.option.Option\n'+M('let a: Option<i32> = Option.Some(3)\na.unwrap_or(0)'),
'unwrap':'use std.core.option.Option\n'+M('let a: Option<i32> = Option.Some(3)\na.unwrap()'),
'opt_map':'use std.core.option.Option\n'+M('let a: Option<i32> = Option.Some(3)\na.map(|x| x + 1).unwrap_or(0)'),
'is_some':'use std.core.option.Option\n'+M('let a: Option<i32> = Option.Some(3)\nif a.is_some() { 1 } else { 0 }'),
'if_let':'use std.core.option.Option\n'+M('let a: Option<i32> = Option.Some(3)\nif let Option.Some(x) = a { x } else { 0 }'),
'let_else':'use std.core.option.Option\n'+M('let a: Option<i32> = Option.Some(3)\nlet Option.Some(x) = a else { return 1 }\nx'),
'enum_short':'enum C { Red, Blue }\n'+M('let c: C = .Red\nmatch c { .Red => 0, .Blue => 1 }'),
'for_range':M('let mut s = 0\nfor i in 0..10 { s += i }\ns'),
'for_range_inc':M('let mut s = 0\nfor i in 1..=10 { s += i }\ns'),
'for_rev':M('let mut s = 0\nfor i in (0..10).rev() { s += i }\ns'),
'for_array':M('let a = [1, 2, 3]\nlet mut s = 0\nfor x in a { s += x }\ns'),
'for_enumerate':M('let a = [1, 2, 3]\nlet mut s = 0\nfor (i, x) in a.enumerate() { s += x }\ns'),
'for_usize_idx':M('let a = [1, 2, 3]\nlet mut s = 0\nfor i in 0..len(a) { s += a[i] }\ns'),
'i32_index':M('let a = [1, 2, 3]\nlet i: i32 = 1\na[i]'),
'compound':M('let mut a = 1\na += 2\na <<= 1\na'),
'widen':M('let a: i32 = 3\nlet b: i64 = a\nb as i32'),
'mix_arith':M('let a: i32 = 3\nlet b: i64 = 4\n(a + b) as i32'),
'int_float':M('let a = 3\nlet b = a as f32 * 0.5\nb as i32'),
'float_int_lit':M('let a: f32 = 1\na as i32'),
'default_arg':'fn f(a: i32, b: i32 = 2) -> i32 { a + b }\n'+M('f(1)'),
'named_arg':'fn f(a: i32, b: i32) -> i32 { a - b }\n'+M('f(a: 3, b: 1)'),
'field_short':P+M('let x = 1\nlet y = 2\nlet p = P { x, y }\np.x'),
'struct_update':P+M('let p = P { x: 1, y: 2 }\nlet q = P { x: 5, ..p }\nq.y'),
'field_default':'struct C { w: i32 = 800, h: i32 = 600 }\n'+M('let c = C { w: 3 }\nc.h'),
'auto_view':P+'fn f(p: view<P>) -> i32 { p.x }\n'+M('let p = P { x: 1, y: 2 }\nf(p) + f(p)'),
'explicit_view':P+'fn f(p: view<P>) -> i32 { p.x }\n'+M('let p = P { x: 1, y: 2 }\nf(view(p)) + f(view(p))'),
'use_after_pass':P+'fn f(p: P) -> i32 { p.x }\n'+M('let p = P { x: 1, y: 2 }\nf(p) + p.y'),
'plain_copy':P+M('let p = P { x: 1, y: 2 }\nlet q = p\nq.x + p.x'),
'struct_eq':P+M('let p = P { x: 1, y: 2 }\nif p == P { x: 1, y: 2 } { 0 } else { 1 }'),
'derive_noimport':'@derive(PartialEq, Clone, Debug)\n'+P+M('let p = P { x: 1, y: 2 }\nif p == p.clone() { 0 } else { 1 }'),
'str_len':M('let s = "abc"\ns.len() as i32'),
'str_eq':M('let s = "abc"\nif s == "abc" { 0 } else { 1 }'),
'str_concat':'use std.text.string.String\n'+M('let s = "ab" + "cd"\n0'),
'string_from':'use std.text.string.String\n'+M('let mut s = String.from("ab")\ns.push_str("c")\ns.len() as i32'),
'str_match':M('let s = "abc"\nmatch s { "abc" => 1, _ => 0 }'),
'str_methods':M('let s = "a,b"\nif s.starts_with("a") && s.contains(",") { 0 } else { 1 }'),
'int_tostring':M('let n = 42\nlet s = n.to_string()\n0'),
'parse_int':M('let n: i32 = "42".parse().unwrap()\nn'),
'hashmap':'use std.collections.HashMap\n'+M('let mut m = HashMap.new()\nm.insert("a", 1)\n0'),
'map_index':'use std.collections.hash_map.HashMap\n'+M('let mut m = HashMap.new()\nm["a"] = 1\nm["a"]'),
'tuple':'fn f() -> (i32, i32) { (1, 2) }\n'+M('let (a, b) = f()\na + b'),
'swap':M('let mut a = 1\nlet mut b = 2\n(a, b) = (b, a)\na'),
'match_range':M('let n = 5\nmatch n { 0 => 0, 1..=9 => 1, _ => 2 }'),
'match_or':M('let n = 5\nmatch n { 1 | 5 => 1, _ => 2 }'),
'match_guard':M('let n = 5\nmatch n { x if x > 3 => 1, _ => 2 }'),
'match_tuple':M('match (1, 2) { (1, y) => y, _ => 0 }'),
'match_block':M('let n = 1\nlet r = match n {\n 1 => {\n  let a = 2\n  a\n }\n _ => 0\n}\nr'),
'else_if':M('let n = 1\nif n > 3 { 1 } else if n > 0 { 2 } else { 3 }'),
'while_break':M('let mut i = 0\nwhile true {\n i += 1\n if i > 3 { break }\n}\ni'),
'loop_val':M('let mut i = 0\nlet r = loop { i += 1\n if i > 3 { break i } }\nr'),
'label':M("let mut n = 0\n'o: for i in 0..3 { for j in 0..3 { if j == 1 { continue 'o }\nn += 1 } }\nn"),
'const':'const N: usize = 3\n'+M('let a = [0; N]\nlen(a) as i32'),
'static_infer':'const N = 3\n'+M('N'),
'closure_cap':M('let k = 2\nlet f = |x: i32| x * k\nf(3)'),
'closure_ret_impl':'fn mk(k: i32) -> impl Fn(i32) -> i32 { move |x| x + k }\n'+M('mk(1)(2)'),
'method_self_short':'struct S { n: i32 }\nimpl S { fn get(self) -> i32 { self.n } }\n'+M('let s = S { n: 1 }\ns.get() + s.get()'),
'oneline_fns':'struct S { n: i32 }\nimpl S { fn a(self: view<Self>) -> i32 { self.n } fn b(self: view<Self>) -> i32 { 2 } }\n'+M('0'),
'block_then_stmt':M('let mut a = 1; if a > 0 { a = 2 } a'),
'iter_chain':M('let a = [1, 2, 3]\na.iter().map(|x| x * 2).sum()'),
'type_infer_empty_arr':M('let a: [i32; 3] = [0; 3]\na[0]'),
'dbg':M('let n = dbg(3)\nn'),
'assert':M('assert(1 == 1)\nassert_eq(1, 1)\n0'),
'panic_todo':'fn f() -> i32 { todo() }\n'+M('0'),
'generic_infer':'fn id<T>(x: T) -> T { x }\n'+M('id(3)'),
'dyn':'trait A { fn a(self: view<Self>) -> i32 }\nstruct S {}\nimpl A for S { fn a(self: view<Self>) -> i32 { 1 } }\nfn f(x: view<dyn A>) -> i32 { x.a() }\n'+M('let s = S {}\nf(view(s))'),
'minmax_abs':M('let a = -3\na.abs() + a.max(2) + min(1, 2)'),
'float_sqrt':M('let a = 9.0\na.sqrt() as i32'),
'unused_var_hex':M('let a = 0xFF_u8\na as i32'),
'char_methods':M("let c = 'a'\nif c.is_alphabetic() { 0 } else { 1 }"),
'read_file':'use std.fs\n'+M('let t = fs.read_to_string("erg.txt")\n0'),
'args':'use std.env\n'+M('let a = env.args()\n0'),
'defer':M('let mut a = 1\ndefer { a = 2 }\n0'),
}
def one(n):
    open(n+'.ax','w',newline='\n').write(T[n])
    if os.path.exists(n+'.exe'): os.remove(n+'.exe')
    try: q=subprocess.run([X,'build','--std-root',STD,n+'.ax','-o',n+'.exe'],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=60)
    except subprocess.TimeoutExpired: return n,'TIMEOUT'
    o=q.stdout+q.stderr
    if os.path.exists(n+'.exe'):
        r=subprocess.run([os.path.abspath(n+'.exe')],capture_output=True,text=True,timeout=10)
        return n,f'OK rc={r.returncode} {r.stdout.strip()[:40]!r}'
    e=re.findall(r'^error.*',o,re.M); h=re.findall(r'help: .*',o)
    return n,'NO '+(e[0][6:130] if e else o[:100])+(' | '+h[0][:90] if h else '')
with c.ThreadPoolExecutor(4) as ex: R=dict(ex.map(one,T))
print('OK:',', '.join(f"{n}[{r[3:]}]" for n,r in R.items() if r.startswith('OK')))
for n,r in R.items():
    if not r.startswith('OK'): print(n,'::',r)
print(sum(r.startswith('OK') for r in R.values()),'of',len(R),'accepted')
