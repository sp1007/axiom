import random,sys
r=random.Random(int(sys.argv[1]))
T=[('A','i64',str(r.randrange(1,10**12))),('B','u8',str(r.randrange(256))),('C','u16',str(r.randrange(65536))),('D','i32',str(r.randrange(1,2**31))),('E','i64',str(r.randrange(1,10**6))),('G','u32',str(r.randrange(2**32)))]
o=['use std.io.print']
for n,t,v in T:o+=['@thread_local',f'static mut {n}: {t} = {v}']
o.append('@thread_local\nstatic mut S: P = P { x: 5, y: 9, z: 3u8 }\n@derive(Copy)\nstruct P { x: i64, y: i32, z: u8 }')
o.append('fn h(a: i64, b: i64, c: i64, d: i64) -> i64 { a ^ (b + c * 3) ^ (d << 1) }')
def tls():
    n,t,v=r.choice(T+[('S.x','i64',0),('S.y','i32',0),('S.z','u8',0)])
    return n,t
main=[]
for f in range(int(sys.argv[2])):
    np=r.randrange(1,6); vs=[f'p{i}' for i in range(np)]
    o.append(f'fn f{f}('+', '.join(v+': i64' for v in vs)+') -> i64 {')
    ms=[]
    def ex():
        k=r.random();a=r.choice(vs);b=r.choice(vs)
        if k<.55:return f'{a} {r.choice("^&|^^")} {b}'
        if k<.65:return f'({a} & 1048575) * ({b} & 1023)'
        if k<.75:return f'({a} >> {r.randrange(1,9)}) ^ {b}'
        if k<.8:return f'({a} & 65535) / (({b} & 63) + 1)'
        if k<.85:return f'({a} >> ({b} & 7))'
        if k<.93:
            n,t=tls();return f'{a} ^ (unsafe {{ {n} }} as i64)'
        return f'h({a}, {b}, {r.choice(vs)}, {r.randrange(99)}) & 1099511627775'
    def body(ind,depth):
        for _ in range(r.randrange(3,9)):
            k=r.random();p='    '*ind
            if k<.3 or not ms:
                v=f'm{len(vs)}'; o.append(f'{p}let mut {v}: i64 = {ex()}')
                if ind==1: vs.append(v);ms.append(v)
                else: o.append(f'{p}{r.choice(ms) if ms else v} = {v} ^ {r.choice(vs)}'); vs.append(v+'_');vs.pop(); cnt[0]+=1
            elif k<.6: m=r.choice(ms);o.append(f'{p}{m} = {ex()}')
            elif k<.85:
                n,t=tls();m=r.choice(ms);x=f't{cnt[0]}';cnt[0]+=1
                o.append(f'{p}let {x} = unsafe {{ {n} }}');o.append(f'{p}{m} = {m} ^ ({x} as i64)')
            elif k<.92:
                n,t=tls();a=r.choice(vs);o.append(f'{p}unsafe {{ {n} = '+(a if t=='i64' else f'({a} & {dict(i32=65535,u8=255,u16=65535,u32=65535)[t]}) as {t}')+' }')
            elif depth<2:
                if r.random()<.5:
                    o.append(f'{p}if {r.choice(vs)} {r.choice(["<",">","=="])} {r.choice(vs)} {{');body(ind+1,depth+1);o.append(p+'}')
                else:
                    i=f'i{cnt[0]}';cnt[0]+=1
                    o.append(f'{p}let mut {i}: i64 = 0');o.append(f'{p}while {i} < {r.randrange(1,5)} {{');body(ind+1,depth+1);o.append(f'{p}    {i} = {i} + 1');o.append(p+'}')
    cnt=[0]
    body(1,0);
    o.append('    '+' ^ '.join(ms+[vs[0]]));o.append('}')
    for _ in range(2):main.append(f'    print_int(f{f}('+', '.join(str(r.randrange(1,2**r.randrange(4,40))) for _ in range(np))+')); print("\\n")')
o.append('fn main() -> i32 {');o+=main;o.append('    0\n}')
print('\n'.join(o))
