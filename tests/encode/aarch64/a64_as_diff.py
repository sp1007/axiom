"""Compares every AArch64 encoder form with a real assembler (T663a).

Usage: a64_as_diff.py <axiomc> [build] [tmp] [root]
Uses aarch64-linux-gnu-as or clang --target=aarch64-linux-gnu when one
is on PATH; otherwise compares against a64_as_words.txt stored beside
this script. When an assembler exists the stored words must match it
too, so the fallback table cannot go stale silently.
"""
import subprocess,os,re,sys
sys.stdout.reconfigure(newline='\n')
ROOT=os.path.abspath(sys.argv[4]) if len(sys.argv)>4 else os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..','..'))
A=os.path.abspath(sys.argv[1]); STD=os.path.join(ROOT,'std')
WORK=os.path.abspath(sys.argv[3]) if len(sys.argv)>3 else os.path.join(ROOT,'build','a64_as_diff')
WORDS=os.path.join(os.path.dirname(os.path.abspath(__file__)),'a64_as_words.txt')
src=open(os.path.join(ROOT,'compiler/target/aarch64/encode/mod.ax'),encoding='utf-8').read()
src=re.sub(r'^module .*$','',src,flags=re.M)
C=[]
def c(call,asm): C.append((call,asm))
for sf,r in((1,'x'),(0,'w')):
    b='true' if sf else 'false'
    c(f'a64_enc_add_imm({b},true,true,3u8,4u8,77u16,true)',f'subs {r}3,{r}4,#77,lsl #12')
    for v in (0xff,0xff00,0x0f0f0f0f,0x80000001,0x55555555,0xfffffffe,0xe00001ff):
        vv=v if not sf else (v|v<<32)
        for o,n in enumerate(('and','orr','eor','ands')): c(f'a64_enc_logical_imm({b},{o}u8,3u8,4u8,{vv}u64)',f'{n} {r}3,{r}4,#{vv}')
    for o,n in ((0,'movn'),(2,'movz'),(3,'movk')): c(f'a64_enc_mov_wide({b},{o}u8,7u8,4660u16,16u8)',f'{n} {r}7,#4660,lsl #16')
    for o,n in enumerate(('sbfm','bfm','ubfm')): c(f'a64_enc_bitfield({b},{o}u8,1u8,2u8,5u8,9u8)',f'{n} {r}1,{r}2,#5,#9')
    c(f'a64_enc_extr({b},1u8,2u8,3u8,7u8)',f'extr {r}1,{r}2,{r}3,#7')
    c(f'a64_enc_cbz({b},true,5u8,-8)',f'cbnz {r}5,.-8')
    for inv in(0,1):
        for o,n in enumerate((('and','orr','eor','ands'),('bic','orn','eon','bics'))[inv]): c(f'a64_enc_logical_reg({b},{o}u8,{"true" if inv else "false"},1u8,2u8,3u8,2u8,4u8)',f'{n} {r}1,{r}2,{r}3,asr #4')
    c(f'a64_enc_add_reg({b},true,false,1u8,2u8,3u8,1u8,4u8)',f'sub {r}1,{r}2,{r}3,lsr #4')
    c(f'a64_enc_add_ext({b},false,false,1u8,2u8,3u8,6u8,2u8)',f'add {r}1,{r}2,w3,sxtw #2')
    c(f'a64_enc_adc({b},true,true,1u8,2u8,3u8)',f'sbcs {r}1,{r}2,{r}3')
    for k,n in enumerate(('csel','csinc','csinv','csneg')): c(f'a64_enc_csel({b},{k}u8,1u8,2u8,3u8,11u8)',f'{n} {r}1,{r}2,{r}3,lt')
    for k,n in ((0,'ccmp'),(1,'ccmn')):
        t='true' if k else 'false'
        c(f'a64_enc_ccmp_reg({b},{t},2u8,3u8,1u8,4u8)',f'{n} {r}2,{r}3,#4,ne'); c(f'a64_enc_ccmp_imm({b},{t},2u8,3u8,1u8,4u8)',f'{n} {r}2,#3,#4,ne')
    for k,n in((0,'madd'),(1,'msub')): c(f'a64_enc_mul({k}u8,{b},1u8,2u8,3u8,4u8)',f'{n} {r}1,{r}2,{r}3,{r}4')
    for o,n in((2,'udiv'),(3,'sdiv'),(8,'lslv'),(9,'lsrv'),(10,'asrv'),(11,'rorv')): c(f'a64_enc_dp2({b},{o}u8,1u8,2u8,3u8)',f'{n} {r}1,{r}2,{r}3')
    for o,n in((0,'rbit'),(1,'rev16'),(2,'rev32' if sf else 'rev'),(3,'rev'),(4,'clz'),(5,'cls')):
        if o==3 and not sf: continue
        c(f'a64_enc_dp1({b},{o}u8,1u8,2u8)',f'{n} {r}1,{r}2')
for k,n in((2,'smull x1,w2,w3'),(3,'umull x1,w2,w3'),(4,'smulh x1,x2,x3'),(5,'umulh x1,x2,x3')): c(f'a64_enc_mul({k}u8,true,1u8,2u8,3u8,31u8)',n)
c('a64_enc_tbz(true,5u8,37u8,16)','tbnz x5,#37,.+16'); c('a64_enc_b(true,-4096)','bl .-4096'); c('a64_enc_b_cond(11u8,64)','b.lt .+64')
c('a64_enc_adr(false,1u8,-5)','adr x1,.-5')
for o,n in enumerate(('br','blr','ret')): c(f'a64_enc_br({o}u8,9u8)',f'{n} x9')
c('a64_enc_svc(0u16)','svc #0');c('a64_enc_brk(1u16)','brk #1');c('a64_enc_nop()','nop');c('a64_enc_clrex()','clrex');c('a64_enc_mrs_tpidr(3u8)','mrs x3,tpidr_el0')
for o,n in((15,'sy'),(11,'ish'),(10,'ishst'),(9,'ishld'),(7,'nsh'),(3,'osh')):
    c(f'a64_enc_barrier(0u8,{o}u8)',f'dmb {n}');c(f'a64_enc_barrier(1u8,{o}u8)',f'dsb {n}')
c('a64_enc_barrier(2u8,15u8)','isb')
for d,r in((1,'d'),(0,'s')):
    b='true' if d else 'false'; O='s' if d else 'd'
    for o,n in enumerate(('fmul','fdiv','fadd','fsub','fmax','fmin','fmaxnm','fminnm')): c(f'a64_enc_fp2({b},{o}u8,1u8,2u8,3u8)',f'{n} {r}1,{r}2,{r}3')
    for o,n in((0,'fmov'),(1,'fabs'),(2,'fneg'),(3,'fsqrt'),(8,'frintn'),(9,'frintp'),(10,'frintm'),(11,'frintz')): c(f'a64_enc_fp1({b},{o}u8,1u8,2u8)',f'{n} {r}1,{r}2')
    c(f'a64_enc_fp1({b},{4 if d else 5}u8,1u8,2u8)',f'fcvt {O}1,{r}2')
    c(f'a64_enc_fcmp({b},1u8,2u8)',f'fcmp {r}1,{r}2'); c(f'a64_enc_fcmp_zero({b},1u8)',f'fcmp {r}1,#0.0'); c(f'a64_enc_fcmp({b},1u8,31u8)',f'fcmp {r}1,{r}31')
    c(f'a64_enc_fcsel({b},1u8,2u8,3u8,0u8)',f'fcsel {r}1,{r}2,{r}3,eq')
    for k,n in enumerate(('fmadd','fmsub','fnmadd','fnmsub')): c(f'a64_enc_fmadd({b},{k}u8,1u8,2u8,3u8,4u8)',f'{n} {r}1,{r}2,{r}3,{r}4')
    for s,g in((1,'x'),(0,'w')):
        t='true' if s else 'false'
        for k,n in((0,f'fcvtzs {g}1,{r}2'),(1,f'fcvtzu {g}1,{r}2'),(2,f'scvtf {r}1,{g}2'),(3,f'ucvtf {r}1,{g}2')): c(f'a64_enc_fp_cvt({k}u8,{t},{b},1u8,2u8)',n)
    g='x' if d else 'w'; c(f'a64_enc_fp_cvt(4u8,{b},{b},1u8,2u8)',f'fmov {g}1,{r}2'); c(f'a64_enc_fp_cvt(5u8,{b},{b},1u8,2u8)',f'fmov {r}1,{g}2')
G={1:('strb w','ldrb w','ldrsb x','ldrsb w'),2:('strh w','ldrh w','ldrsh x','ldrsh w'),4:('str w','ldr w','ldrsw x',None),8:('str x','ldr x',None,None)}
U=lambda m:re.sub(r'^(str|ldr)',lambda x:x.group(1)[:-1]+'ur' if 0 else {'str':'stur','ldr':'ldur'}[x.group(1)],m)
for s,ms in G.items():
    for o,m in enumerate(ms):
        if m is None:
            c(f'a64_enc_ldst_unsigned({s}u8,false,{o}u8,1u8,2u8,0)','!reject'); c(f'a64_enc_ldst_imm9({s}u8,false,{o}u8,0u8,1u8,2u8,0)','!reject'); c(f'a64_enc_ldst_reg({s}u8,false,{o}u8,1u8,2u8,3u8,3u8,0u8)','!reject'); continue
        c(f'a64_enc_ldst_unsigned({s}u8,false,{o}u8,1u8,2u8,{s*9})',f'{m}1,[x2,#{s*9}]')
        c(f'a64_enc_ldst_imm9({s}u8,false,{o}u8,0u8,1u8,2u8,-7)',f'{U(m)}1,[x2,#-7]')
        c(f'a64_enc_ldst_imm9({s}u8,false,{o}u8,1u8,1u8,2u8,-7)',f'{m}1,[x2],#-7'); c(f'a64_enc_ldst_imm9({s}u8,false,{o}u8,3u8,1u8,2u8,-7)',f'{m}1,[x2,#-7]!')
        sh={1:0,2:1,4:2,8:3}[s]
        c(f'a64_enc_ldst_reg({s}u8,false,{o}u8,1u8,2u8,3u8,6u8,{sh}u8)',f'{m}1,[x2,w3,sxtw'+(f' #{sh}]' if sh else ']'))
for s,r,sh in((1,'b',0),(2,'h',1),(4,'s',2),(8,'d',3),(16,'q',4)):
    for o,n in((0,'str'),(1,'ldr')):
        c(f'a64_enc_ldst_unsigned({s}u8,true,{o}u8,1u8,2u8,{s*9})',f'{n} {r}1,[x2,#{s*9}]'); c(f'a64_enc_ldst_imm9({s}u8,true,{o}u8,3u8,1u8,2u8,-16)',f'{n} {r}1,[x2,#-16]!')
        if sh: c(f'a64_enc_ldst_reg({s}u8,true,{o}u8,1u8,2u8,3u8,3u8,{sh}u8)',f'{n} {r}1,[x2,x3,lsl #{sh}]')
for s,v,r in((4,0,'w'),(8,0,'x'),(4,1,'s'),(8,1,'d'),(16,1,'q')):
    for l,n in((0,'stp'),(1,'ldp')):
        for i,a in((1,f'[x3],#{-2*s}'),(2,f'[x3,#{-2*s}]'),(3,f'[x3,#{-2*s}]!')): c(f'a64_enc_ldst_pair({s}u8,{"true" if v else "false"},{"true" if l else "false"},false,{i}u8,1u8,2u8,3u8,{-2*s})',f'{n} {r}1,{r}2,{a}')
c('a64_enc_ldst_pair(4u8,false,true,true,2u8,1u8,2u8,3u8,8)','ldpsw x1,x2,[x3,#8]')
sfx={1:('b','w'),2:('h','w'),4:('','w'),8:('','x')}
for s,(x,r) in sfx.items():
    for k,n in((0,'ldxr'),(2,'ldaxr'),(4,'ldar'),(5,'stlr'),(6,'ldapr')): c(f'a64_enc_atomic_single({k}u8,{s}u8,1u8,2u8,31u8)',f'{n}{x} {r}1,[x2]')
    for k,n in((1,'stxr'),(3,'stlxr')): c(f'a64_enc_atomic_single({k}u8,{s}u8,1u8,2u8,3u8)',f'{n}{x} w3,{r}1,[x2]')
    for a,l in((0,0),(1,0),(0,1),(1,1)):
        q=('a' if a else '')+('l' if l else ''); t=('true' if a else 'false')+','+('true' if l else 'false')
        c(f'a64_enc_cas({s}u8,{t},3u8,1u8,2u8)',f'cas{q}{x} {r}3,{r}1,[x2]')
        for o,n in enumerate(('ldadd','ldclr','ldeor','ldset','ldsmax','ldsmin','ldumax','ldumin','swp')): c(f'a64_enc_lse_rmw({o}u8,{s}u8,{t},3u8,1u8,2u8)',f'{n}{q}{x} {r}3,{r}1,[x2]')
c('a64_enc_casp(true,true,true,2u8,4u8,6u8)','caspal x2,x3,x4,x5,[x6]')
T={8:('8b','16b'),16:('4h','8h'),32:('2s','4s')}
for l,(a,bq) in T.items():
    for q,t in((0,a),(1,bq)):
        for k,n in enumerate(('add','sub','mul','and','orr','eor','bic','cmeq')):
            if (k==2 and l==8) or (3<=k<=6 and l!=8): continue
            c(f'a64_enc_neon3({k}u8,{"true" if q else "false"},{l}u8,1u8,2u8,3u8)',f'{n} v1.{t},v2.{t},v3.{t}')
        c(f'a64_enc_dup_gpr({"true" if q else "false"},{l}u8,1u8,2u8)',f'dup v1.{t},w2')
c('a64_enc_dup_gpr(true,64u8,1u8,2u8)','dup v1.2d,x2')
for k,n in enumerate(('fadd','fsub','fmul','fdiv')):
    c(f'a64_enc_neon_fp3({k}u8,true,1u8,2u8,3u8)',f'{n} v1.2d,v2.2d,v3.2d'); c(f'a64_enc_neon_fp3({k}u8,false,1u8,2u8,3u8)',f'{n} v1.4s,v2.4s,v3.4s')

# Extra registers (0, 15, 30, 31) and immediate limits per form (T663a).
for sf,r in((1,'x'),(0,'w')):
    b='true' if sf else 'false'
    for rd,rn in((0,15),(15,30),(30,0)):
        c(f'a64_enc_add_imm({b},false,false,{rd}u8,{rn}u8,4095u16,false)',f'add {r}{rd},{r}{rn},#4095')
        c(f'a64_enc_add_imm({b},false,false,{rd}u8,{rn}u8,0u16,true)',f'add {r}{rd},{r}{rn},#0,lsl #12')
        c(f'a64_enc_logical_reg({b},0u8,false,{rd}u8,{rn}u8,30u8,0u8,0u8)',f'and {r}{rd},{r}{rn},{r}30')
        c(f'a64_enc_csel({b},0u8,{rd}u8,{rn}u8,15u8,14u8)',f'csel {r}{rd},{r}{rn},{r}15,al')
    if sf: c('a64_enc_add_imm(true,false,false,31u8,31u8,16u16,false)','add sp,sp,#16')
    lim=63 if sf else 31
    c(f'a64_enc_bitfield({b},2u8,0u8,15u8,{lim}u8,{lim}u8)',f'ubfm {r}0,{r}15,#{lim},#{lim}')
    c(f'a64_enc_extr({b},30u8,15u8,0u8,{lim}u8)',f'extr {r}30,{r}15,{r}0,#{lim}')
    c(f'a64_enc_mov_wide({b},2u8,30u8,65535u16,{48 if sf else 16}u8)',f'movz {r}30,#65535,lsl #{48 if sf else 16}')
    c(f'a64_enc_cbz({b},false,30u8,1048572)',f'cbz {r}30,.+1048572')
    c(f'a64_enc_ccmp_reg({b},true,30u8,15u8,0u8,15u8)',f'ccmn {r}30,{r}15,#15,eq')
    c(f'a64_enc_ccmp_imm({b},false,0u8,31u8,15u8,0u8)',f'ccmp {r}0,#31,#0,nv')
for v in (1,3,0x8000000000000000,0x00ff00ff00ff00ff,0xaaaaaaaaaaaaaaaa):
    c(f'a64_enc_logical_imm(true,1u8,0u8,15u8,{v}u64)',f'orr x0,x15,#{v}')
for v in (1,3,0x80000000,0x00ff00ff,0xaaaaaaaa,0x7fffffff):
    c(f'a64_enc_logical_imm(false,1u8,0u8,15u8,{v}u64)',f'orr w0,w15,#{v}')
c('a64_enc_logical_imm(true,1u8,0u8,15u8,0u64)','!reject')
c('a64_enc_logical_imm(false,1u8,0u8,15u8,4294967295u64)','!reject')
c('a64_enc_b(false,134217724)','b .+134217724'); c('a64_enc_b(false,-134217728)','b .-134217728')
c('a64_enc_b_cond(0u8,-1048576)','b.eq .-1048576')
c('a64_enc_tbz(false,30u8,63u8,-32768)','tbz x30,#63,.-32768')
c('a64_enc_adr(false,30u8,1048575)','adr x30,.+1048575')
for d,r in((1,'d'),(0,'s')):
    b='true' if d else 'false'
    c(f'a64_enc_fcmp_zero({b},30u8)',f'fcmp {r}30,#0.0'); c(f'a64_enc_fcmp({b},0u8,30u8)',f'fcmp {r}0,{r}30')
    c(f'a64_enc_fmadd({b},2u8,30u8,15u8,0u8,31u8)',f'fnmadd {r}30,{r}15,{r}0,{r}31')
    c(f'a64_enc_fp2({b},3u8,31u8,30u8,15u8)',f'fsub {r}31,{r}30,{r}15')
for s,m in((1,'ldrb w'),(2,'ldrh w'),(4,'ldr w'),(8,'ldr x')):
    c(f'a64_enc_ldst_unsigned({s}u8,false,1u8,30u8,31u8,{s*4095})',f'{m}30,[sp,#{s*4095}]')
    c(f'a64_enc_ldst_imm9({s}u8,false,1u8,0u8,0u8,15u8,255)',f'{U(m)}0,[x15,#255]')
    c(f'a64_enc_ldst_imm9({s}u8,false,0u8,3u8,15u8,30u8,-256)',f'{m.replace("ldr","str")}15,[x30,#-256]!')
for s,x,r in((1,'b','w'),(8,'','x')):
    c(f'a64_enc_atomic_single(6u8,{s}u8,30u8,15u8,31u8)',f'ldapr{x} {r}30,[x15]')
    c(f'a64_enc_atomic_single(4u8,{s}u8,0u8,30u8,31u8)',f'ldar{x} {r}0,[x30]')
for k,n in enumerate(('fadd','fsub','fmul','fdiv')):
    c(f'a64_enc_neon_fp3({k}u8,true,30u8,15u8,0u8)',f'{n} v30.2d,v15.2d,v0.2d')
    c(f'a64_enc_neon_fp3({k}u8,false,31u8,30u8,15u8)',f'{n} v31.4s,v30.4s,v15.4s')

# Vector/hint forms (T664b) with even/odd register fields differing.
T={8:('b',16),16:('h',8),32:('s',4),64:('d',2)}
for l,(t,n) in T.items():
    a=f'{n}{t}'
    for ld,m in((1,'ld1'),(0,'st1')):
        b='true' if ld else 'false'
        c(f'a64_enc_ld1_st1({b},true,{l}u8,2u8,4u8,0u8,0u8)',f'{m} {{v2.{a}}},[x4]')
        c(f'a64_enc_ld1_st1({b},true,{l}u8,3u8,4u8,1u8,0u8)',f'{m} {{v3.{a}}},[x4],#16')
        c(f'a64_enc_ld1_st1({b},true,{l}u8,30u8,15u8,2u8,5u8)',f'{m} {{v30.{a}}},[x15],x5')
        c(f'a64_enc_ld1_st1({b},false,{l}u8,2u8,4u8,0u8,0u8)',f'{m} {{v2.{n//2}{t}}},[x4]' if l!=64 else f'{m} {{v2.1d}},[x4]')
    for k,m in enumerate(('zip1','zip2','uzp1','uzp2','trn1','trn2')):
        c(f'a64_enc_neon_permute({k}u8,{l}u8,1u8,2u8,3u8)',f'{m} v1.{a},v2.{a},v3.{a}')
        c(f'a64_enc_neon_permute({k}u8,{l}u8,30u8,15u8,0u8)',f'{m} v30.{a},v15.{a},v0.{a}')
        c(f'a64_enc_neon_permute({k}u8,{l}u8,2u8,3u8,4u8)',f'{m} v2.{a},v3.{a},v4.{a}')
    for k,m in enumerate(('add','sub','mul','and','orr','eor','bic','cmeq')):
        ok=not((k==2 and l in(8,64)) or (3<=k<=6 and l!=8))
        c(f'a64_enc_neon3({k}u8,true,{l}u8,1u8,2u8,3u8)',f'{m} v1.{a},v2.{a},v3.{a}' if ok else '!reject')
        c(f'a64_enc_neon3({k}u8,true,{l}u8,30u8,15u8,0u8)',f'{m} v30.{a},v15.{a},v0.{a}' if ok else '!reject')
c('a64_enc_neon_ext(1u8,2u8,3u8,5u8)','ext v1.16b,v2.16b,v3.16b,#5')
c('a64_enc_neon_ext(30u8,15u8,0u8,15u8)','ext v30.16b,v15.16b,v0.16b,#15')
c('a64_enc_neon_bsl(1u8,2u8,3u8)','bsl v1.16b,v2.16b,v3.16b')
c('a64_enc_neon_bsl(30u8,15u8,0u8)','bsl v30.16b,v15.16b,v0.16b')
for k,m in enumerate(('bti c','bti j','bti jc','paciasp','autiasp','pacibsp','autibsp')):
    c(f'a64_enc_hint({k}u8)',m)
# SP adjust / word bytes via wrappers appended to the probe source.
c('sp_first(true,5000u32)','sub sp,sp,#4096')
c('sp_second(true,5000u32)','sub sp,sp,#904')
c('sp_first(false,16u32)','add sp,sp,#16')
c('wb(0x11223344u32)','!reject')
src+="""
fn sp_first(is_sub: bool, amount: u32) -> A64Enc { a64_enc_sp_adjust(is_sub, amount).first }
fn sp_second(is_sub: bool, amount: u32) -> A64Enc { a64_enc_sp_adjust(is_sub, amount).second }
fn wb(word: u32) -> A64Enc {
 let b = a64_enc_word_bytes(word)
 if b[0] == 0x44u8 && b[1] == 0x33u8 && b[2] == 0x22u8 && b[3] == 0x11u8 {
  return A64Enc { word: 0u32, error: 99u8 }
 }
 A64Enc { word: 0u32, error: 0u8 }
}
"""
# Coverage gate: every pub fn a64_enc_* must appear in a case above.
covered=set(re.findall(r'a64_enc_[a-z0-9_]+',' '.join(x for x,_ in C))) | {n for n in re.findall(r'a64_enc_[a-z0-9_]+',src) if src.count(n)>1}
declared=set(re.findall(r'^pub fn (a64_enc_[a-z0-9_]+)',src,flags=re.M))
missing=sorted(declared-covered)
if missing:
    print('encoder functions with no assembler comparison:',', '.join(missing)); raise SystemExit(1)


import shutil,struct
os.makedirs(WORK,exist_ok=True); os.chdir(WORK)
asm=[a if a!='!reject' else 'nop' for _,a in C]
open('t.s','w',newline='\n').write('.text\n'+'\n'.join(asm)+'\n')
def assemble():
    if shutil.which('aarch64-linux-gnu-as'):
        cmd=['aarch64-linux-gnu-as','-march=armv8.5-a+pauth+bti','t.s','-o','t.o']
    elif shutil.which('clang'):
        cmd=['clang','--target=aarch64-linux-gnu','-march=armv8.5-a+pauth+bti','-c','t.s','-o','t.o']
    else:
        return None
    r=subprocess.run(cmd,capture_output=True,text=True)
    if r.returncode: print(r.stderr[:3000]); raise SystemExit(1)
    o=open('t.o','rb').read(); shoff,=struct.unpack_from('<Q',o,0x28)
    shentsize,shnum,shstrndx=struct.unpack_from('<HHH',o,0x3a)
    secs=[struct.unpack_from('<IIQQQQIIQQ',o,shoff+i*shentsize) for i in range(shnum)]
    st=secs[shstrndx]; names=o[st[4]:st[4]+st[5]]; d=b''
    for sec in secs:
        nm=names[sec[0]:names.index(bytes([0]),sec[0])].decode()
        if nm=='.text': d=o[sec[4]:sec[4]+sec[5]]
    return [int.from_bytes(d[i:i+4],'little') for i in range(0,len(d),4)]
want=assemble()
stored=None
if os.path.exists(WORDS):
    stored=[int(x,16) for x in open(WORDS).read().split()]
if want is None:
    if stored is None: print('no assembler and no stored words'); raise SystemExit(1)
    want=stored
elif os.environ.get('A64_WRITE_WORDS'):
    open(WORDS,'w',newline='\n').write('\n'.join(f'{w:08x}' for w in want)+'\n')
elif stored is not None and stored!=want:
    print('stored words differ from assembler'); raise SystemExit(1)
assert len(want)==len(C),(len(want),len(C))
body=src
for i in range(0,len(C),40): body+=f'\nfn g{i}() {{\n'+''.join(f' p({x});\n' for x,_ in C[i:i+40])+'}\n'
body+='\nfn p(e: A64Enc) { print_int(e.word as i64); print(" "); print_int(e.error as i64); print("\\n"); }\nfn main() -> i32 {\n'+''.join(f' g{i}();\n' for i in range(0,len(C),40))+' 0 }\n'
open('t.ax','w',newline='\n').write(body)
exe='t.exe' if sys.platform.startswith('win') else 't'
r=subprocess.run([A,'build','-O1','--std-root',STD,'t.ax','-o',exe],capture_output=True,text=True)
if r.returncode: print(r.stderr[:2000]); raise SystemExit(1)
out=subprocess.run([os.path.abspath(exe)],capture_output=True,text=True).stdout.split('\n')
bad=0
for (x,a),w,o in zip(C,want,out):
    g,e=map(int,o.split()); g&=0xffffffff
    if (a=='!reject' and e==0) or (a!='!reject' and (e or g!=w)): bad+=1; print(f'{a:36} want {w:08x} got {g:08x} err {e}  {x}')
print(len(C),'checked',bad,'wrong')
if bad: raise SystemExit(1)
print('A64-AS-DIFF-OK')
