#!/usr/bin/env python3
"""T471: byte-exact encoding check for x86-64 0F38/0F3A opcode maps, 2-byte (C5) & 3-byte (C4)
VEX prefix emission, VZEROUPPER, FMA3, 4-operand is4 blend, VSIB gather, and non-temporal /
prefetch instructions in `compiler/target/x64/encode.ax` (SPEC-43 AXS-SBE-003, 022, 030..032).

Usage (exec manifest): encode_simd_vex.py <compiler> <root> <tmp>

1. Every vector's expected bytes are verified against GNU `as` (+ `objcopy -O binary`) on every run
   (vector table drift is a failure; GNU as is required).
2. A program embedding the *live* `compiler/target/x64/encode.ax` (plus `coff_stub.ax.in`) calls
   each encoder and checks its bytes in --interp, native -O0, and native -O1.
Prints `ENCODE-SIMD-VEX PASS <n>` on success.
"""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# (AT&T assembly, Axiom encoder call, expected bytes)
VECTORS = [
    # --- 1. SSSE3 / SSE4.1 0F 38 Map (XMM0..XMM15, reg-reg & reg-mem) ---
    ('pshufb %xmm1,%xmm0', 'x64_pshufb_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 00 c1'),
    ('pshufb %xmm15,%xmm8', 'x64_pshufb_rr(mut_view(sec), REG_XMM8, REG_XMM15)', '66 45 0f 38 00 c7'),
    ('pshufb (%rcx),%xmm2', 'x64_pshufb_rm(mut_view(sec), REG_XMM2, x64_mem_base(REG_RCX))', '66 0f 38 00 11'),
    ('pmulld %xmm1,%xmm0', 'x64_pmulld_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 40 c1'),
    ('pmulld %xmm10,%xmm9', 'x64_pmulld_rr(mut_view(sec), REG_XMM9, REG_XMM10)', '66 45 0f 38 40 ca'),
    ('pmulld 16(%r8,%r9,4),%xmm12', 'x64_pmulld_rm(mut_view(sec), REG_XMM12, x64_mem_index_disp(REG_R8, REG_R9, 4u8, 16))', '66 47 0f 38 40 64 88 10'),
    ('pblendvb %xmm0,%xmm2,%xmm1', 'x64_pblendvb_rr(mut_view(sec), REG_XMM1, REG_XMM2)', '66 0f 38 10 ca'),
    ('pblendvb %xmm0,%xmm14,%xmm11', 'x64_pblendvb_rr(mut_view(sec), REG_XMM11, REG_XMM14)', '66 45 0f 38 10 de'),
    ('blendvps %xmm0,%xmm3,%xmm2', 'x64_blendvps_rr(mut_view(sec), REG_XMM2, REG_XMM3)', '66 0f 38 14 d3'),
    ('blendvpd %xmm0,%xmm9,%xmm4', 'x64_blendvpd_rr(mut_view(sec), REG_XMM4, REG_XMM9)', '66 41 0f 38 15 e1'),
    ('ptest %xmm1,%xmm0', 'x64_ptest_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 17 c1'),
    ('ptest %xmm15,%xmm15', 'x64_ptest_rr(mut_view(sec), REG_XMM15, REG_XMM15)', '66 45 0f 38 17 ff'),
    ('ptest -16(%rbp),%xmm8', 'x64_ptest_rm(mut_view(sec), REG_XMM8, x64_mem_base_disp(REG_RBP, -16))', '66 44 0f 38 17 45 f0'),
    ('pcmpeqq %xmm1,%xmm0', 'x64_pcmpeqq_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 29 c1'),
    ('pmovsxbw %xmm1,%xmm0', 'x64_pmovsxbw_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 20 c1'),
    ('pmovsxbd %xmm2,%xmm1', 'x64_pmovsxbd_rr(mut_view(sec), REG_XMM1, REG_XMM2)', '66 0f 38 21 ca'),
    ('pmovsxbq %xmm3,%xmm2', 'x64_pmovsxbq_rr(mut_view(sec), REG_XMM2, REG_XMM3)', '66 0f 38 22 d3'),
    ('pmovsxwd %xmm4,%xmm3', 'x64_pmovsxwd_rr(mut_view(sec), REG_XMM3, REG_XMM4)', '66 0f 38 23 dc'),
    ('pmovsxwq %xmm5,%xmm4', 'x64_pmovsxwq_rr(mut_view(sec), REG_XMM4, REG_XMM5)', '66 0f 38 24 e5'),
    ('pmovsxdq %xmm13,%xmm10', 'x64_pmovsxdq_rr(mut_view(sec), REG_XMM10, REG_XMM13)', '66 45 0f 38 25 d5'),
    ('pmovzxbw %xmm1,%xmm0', 'x64_pmovzxbw_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 30 c1'),
    ('pmovzxbd %xmm2,%xmm1', 'x64_pmovzxbd_rr(mut_view(sec), REG_XMM1, REG_XMM2)', '66 0f 38 31 ca'),
    ('pmovzxbq %xmm3,%xmm2', 'x64_pmovzxbq_rr(mut_view(sec), REG_XMM2, REG_XMM3)', '66 0f 38 32 d3'),
    ('pmovzxwd %xmm4,%xmm3', 'x64_pmovzxwd_rr(mut_view(sec), REG_XMM3, REG_XMM4)', '66 0f 38 33 dc'),
    ('pmovzxwq %xmm5,%xmm4', 'x64_pmovzxwq_rr(mut_view(sec), REG_XMM4, REG_XMM5)', '66 0f 38 34 e5'),
    ('pmovzxdq (%r12),%xmm11', 'x64_pmovzxdq_rm(mut_view(sec), REG_XMM11, x64_mem_base(REG_R12))', '66 45 0f 38 35 1c 24'),
    ('pminsd %xmm1,%xmm0', 'x64_pminsd_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 39 c1'),
    ('pminud %xmm9,%xmm8', 'x64_pminud_rr(mut_view(sec), REG_XMM8, REG_XMM9)', '66 45 0f 38 3b c1'),
    ('pmaxsd %xmm1,%xmm0', 'x64_pmaxsd_rr(mut_view(sec), REG_XMM0, REG_XMM1)', '66 0f 38 3d c1'),
    ('pmaxud %xmm15,%xmm7', 'x64_pmaxud_rr(mut_view(sec), REG_XMM7, REG_XMM15)', '66 41 0f 38 3f ff'),

    # --- 2. SSE4.1 0F 3A Map (with imm8, REX.W for Q variants) ---
    ('roundps $9,%xmm1,%xmm0', 'x64_roundps_rri(mut_view(sec), REG_XMM0, REG_XMM1, 9u8)', '66 0f 3a 08 c1 09'),
    ('roundpd $10,%xmm15,%xmm8', 'x64_roundpd_rri(mut_view(sec), REG_XMM8, REG_XMM15, 10u8)', '66 45 0f 3a 09 c7 0a'),
    ('roundps $8,(%rsp),%xmm3', 'x64_roundps_rmi(mut_view(sec), REG_XMM3, x64_mem_base(REG_RSP), 8u8)', '66 0f 3a 08 1c 24 08'),
    ('blendps $5,%xmm2,%xmm1', 'x64_blendps_rri(mut_view(sec), REG_XMM1, REG_XMM2, 5u8)', '66 0f 3a 0c ca 05'),
    ('blendpd $3,%xmm10,%xmm9', 'x64_blendpd_rri(mut_view(sec), REG_XMM9, REG_XMM10, 3u8)', '66 45 0f 3a 0d ca 03'),
    ('pblendw $0x55,%xmm1,%xmm0', 'x64_pblendw_rri(mut_view(sec), REG_XMM0, REG_XMM1, 0x55u8)', '66 0f 3a 0e c1 55'),
    ('pinsrb $3,%eax,%xmm0', 'x64_pinsrb_rri(mut_view(sec), REG_XMM0, REG_RAX, 3u8)', '66 0f 3a 20 c0 03'),
    ('pinsrb $15,%r11d,%xmm14', 'x64_pinsrb_rri(mut_view(sec), REG_XMM14, REG_R11, 15u8)', '66 45 0f 3a 20 f3 0f'),
    ('pinsrd $2,%ecx,%xmm0', 'x64_pinsrd_rri(mut_view(sec), REG_XMM0, REG_RCX, 2u8)', '66 0f 3a 22 c1 02'),
    ('pinsrd $1,(%rdx),%xmm9', 'x64_pinsrd_rmi(mut_view(sec), REG_XMM9, x64_mem_base(REG_RDX), 1u8)', '66 44 0f 3a 22 0a 01'),
    ('pinsrq $1,%rax,%xmm0', 'x64_pinsrq_rri(mut_view(sec), REG_XMM0, REG_RAX, 1u8)', '66 48 0f 3a 22 c0 01'),
    ('pinsrq $0,%r15,%xmm13', 'x64_pinsrq_rri(mut_view(sec), REG_XMM13, REG_R15, 0u8)', '66 4d 0f 3a 22 ef 00'),
    ('pextrb $7,%xmm0,%eax', 'x64_pextrb_rri(mut_view(sec), REG_RAX, REG_XMM0, 7u8)', '66 0f 3a 14 c0 07'),
    ('pextrb $1,%xmm12,%r9d', 'x64_pextrb_rri(mut_view(sec), REG_R9, REG_XMM12, 1u8)', '66 45 0f 3a 14 e1 01'),
    ('pextrd $3,%xmm1,%edx', 'x64_pextrd_rri(mut_view(sec), REG_RDX, REG_XMM1, 3u8)', '66 0f 3a 16 ca 03'),
    ('pextrd $2,%xmm10,8(%rcx)', 'x64_pextrd_mri(mut_view(sec), x64_mem_base_disp(REG_RCX, 8), REG_XMM10, 2u8)', '66 44 0f 3a 16 51 08 02'),
    ('pextrq $1,%xmm0,%rax', 'x64_pextrq_rri(mut_view(sec), REG_RAX, REG_XMM0, 1u8)', '66 48 0f 3a 16 c0 01'),
    ('pextrq $0,%xmm15,%r14', 'x64_pextrq_rri(mut_view(sec), REG_R14, REG_XMM15, 0u8)', '66 4d 0f 3a 16 fe 00'),
    ('insertps $0x10,%xmm2,%xmm1', 'x64_insertps_rri(mut_view(sec), REG_XMM1, REG_XMM2, 0x10u8)', '66 0f 3a 21 ca 10'),

    # --- 3. 2-Byte VEX (C5) Auto-Selection (mmmm=0F, W=0, ~X=1, ~B=1) ---
    ('vzeroupper', 'x64_vzeroupper(mut_view(sec))', 'c5 f8 77'),
    ('vpaddd %xmm2,%xmm1,%xmm0', 'x64_vpaddd_rrr(mut_view(sec), X64_VEX_L128, REG_XMM0, REG_XMM1, REG_XMM2)', 'c5 f1 fe c2'),
    ('vpaddd %ymm2,%ymm1,%ymm0', 'x64_vpaddd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c5 f5 fe c2'),
    ('vpaddd %ymm2,%ymm9,%ymm8', 'x64_vpaddd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM8, REG_YMM9, REG_YMM2)', 'c5 35 fe c2'),
    ('vaddps %xmm2,%xmm1,%xmm0', 'x64_vaddps_rrr(mut_view(sec), X64_VEX_L128, REG_XMM0, REG_XMM1, REG_XMM2)', 'c5 f0 58 c2'),
    ('vaddps %ymm5,%ymm4,%ymm3', 'x64_vaddps_rrr(mut_view(sec), X64_VEX_L256, REG_YMM3, REG_YMM4, REG_YMM5)', 'c5 dc 58 dd'),
    ('vaddpd %ymm7,%ymm6,%ymm15', 'x64_vaddpd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM15, REG_YMM6, REG_YMM7)', 'c5 4d 58 ff'),
    ('vsubps %ymm1,%ymm2,%ymm0', 'x64_vsubps_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM2, REG_YMM1)', 'c5 ec 5c c1'),
    ('vmulpd %ymm3,%ymm2,%ymm1', 'x64_vmulpd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM1, REG_YMM2, REG_YMM3)', 'c5 ed 59 cb'),
    ('vdivps %xmm4,%xmm3,%xmm2', 'x64_vdivps_rrr(mut_view(sec), X64_VEX_L128, REG_XMM2, REG_XMM3, REG_XMM4)', 'c5 e0 5e d4'),
    ('vsqrtpd %ymm1,%ymm0', 'x64_vsqrtpd_rr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1)', 'c5 fd 51 c1'),
    ('vmovdqa %ymm1,%ymm0', 'x64_vmovdqa_rr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1)', 'c5 fd 6f c1'),
    ('vmovdqu (%rcx),%ymm0', 'x64_vmovdqu_rm(mut_view(sec), X64_VEX_L256, REG_YMM0, x64_mem_base(REG_RCX))', 'c5 fe 6f 01'),
    ('vmovdqu %ymm8,32(%rdx)', 'x64_vmovdqu_mr(mut_view(sec), X64_VEX_L256, x64_mem_base_disp(REG_RDX, 32), REG_YMM8)', 'c5 7e 7f 42 20'),
    ('vmovaps (%rax),%ymm12', 'x64_vmovaps_rm(mut_view(sec), X64_VEX_L256, REG_YMM12, x64_mem_base(REG_RAX))', 'c5 7c 28 20'),
    ('vmovups %xmm3,-16(%rbp)', 'x64_vmovups_mr(mut_view(sec), X64_VEX_L128, x64_mem_base_disp(REG_RBP, -16), REG_XMM3)', 'c5 f8 11 5d f0'),
    ('vpxor %ymm2,%ymm1,%ymm0', 'x64_vpxor_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c5 f5 ef c2'),

    # --- 4. 3-Byte VEX (C4) Selection (~B=0, ~X=0, W=1, mmmm=0F38, mmmm=0F3A) ---
    ('vpaddd %ymm10,%ymm9,%ymm8', 'x64_vpaddd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM8, REG_YMM9, REG_YMM10)', 'c4 41 35 fe c2'),
    ('vaddps %ymm15,%ymm14,%ymm13', 'x64_vaddps_rrr(mut_view(sec), X64_VEX_L256, REG_YMM13, REG_YMM14, REG_YMM15)', 'c4 41 0c 58 ef'),
    ('vmovdqu (%r8,%r9,2),%ymm11', 'x64_vmovdqu_rm(mut_view(sec), X64_VEX_L256, REG_YMM11, x64_mem_index(REG_R8, REG_R9, 2u8))', 'c4 01 7e 6f 1c 48'),
    ('vmovdqa (%r15),%ymm0', 'x64_vmovdqa_rm(mut_view(sec), X64_VEX_L256, REG_YMM0, x64_mem_base(REG_R15))', 'c4 c1 7d 6f 07'),
    ('vpmulld %ymm2,%ymm1,%ymm0', 'x64_vpmulld_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 40 c2'),
    ('vpmulld %xmm15,%xmm14,%xmm13', 'x64_vpmulld_rrr(mut_view(sec), X64_VEX_L128, REG_XMM13, REG_XMM14, REG_XMM15)', 'c4 42 09 40 ef'),
    ('vpshufb %ymm2,%ymm1,%ymm0', 'x64_vpshufb_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 00 c2'),
    ('vpermd %ymm2,%ymm1,%ymm0', 'x64_vpermd_rrr(mut_view(sec), REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 36 c2'),
    ('vpermq $0x1b,%ymm1,%ymm0', 'x64_vpermq_rri(mut_view(sec), REG_YMM0, REG_YMM1, 0x1bu8)', 'c4 e3 fd 00 c1 1b'),
    ('vpermq $0xe4,%ymm15,%ymm8', 'x64_vpermq_rri(mut_view(sec), REG_YMM8, REG_YMM15, 0xe4u8)', 'c4 43 fd 00 c7 e4'),
    ('vpsllvd %ymm2,%ymm1,%ymm0', 'x64_vpsllvd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 47 c2'),
    ('vpsllvq %ymm10,%ymm9,%ymm8', 'x64_vpsllvq_rrr(mut_view(sec), X64_VEX_L256, REG_YMM8, REG_YMM9, REG_YMM10)', 'c4 42 b5 47 c2'),
    ('vpsrlvd %xmm2,%xmm1,%xmm0', 'x64_vpsrlvd_rrr(mut_view(sec), X64_VEX_L128, REG_XMM0, REG_XMM1, REG_XMM2)', 'c4 e2 71 45 c2'),
    ('vpsrlvq %ymm2,%ymm1,%ymm0', 'x64_vpsrlvq_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 f5 45 c2'),
    ('vpsravd %ymm2,%ymm1,%ymm0', 'x64_vpsravd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 46 c2'),

    # --- 5. 4-Operand VEX `is4` Blend & VSIB Gather ---
    ('vblendvps %xmm3,%xmm2,%xmm1,%xmm0', 'x64_vblendvps_rrrr(mut_view(sec), X64_VEX_L128, REG_XMM0, REG_XMM1, REG_XMM2, REG_XMM3)', 'c4 e3 71 4a c2 30'),
    ('vblendvps %ymm15,%ymm14,%ymm13,%ymm12', 'x64_vblendvps_rrrr(mut_view(sec), X64_VEX_L256, REG_YMM12, REG_YMM13, REG_YMM14, REG_YMM15)', 'c4 43 15 4a e6 f0'),
    ('vblendvpd %ymm11,(%rcx),%ymm9,%ymm8', 'x64_vblendvpd_rrmr(mut_view(sec), X64_VEX_L256, REG_YMM8, REG_YMM9, x64_mem_base(REG_RCX), REG_YMM11)', 'c4 63 35 4b 01 b0'),
    ('vpblendvb %ymm4,%ymm3,%ymm2,%ymm1', 'x64_vpblendvb_rrrr(mut_view(sec), X64_VEX_L256, REG_YMM1, REG_YMM2, REG_YMM3, REG_YMM4)', 'c4 e3 6d 4c cb 40'),
    ('vgatherdps %ymm2,(%rcx,%ymm1,4),%ymm0', 'x64_vgatherdps(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_RCX, REG_YMM1, 4u8, 0, REG_YMM2)', 'c4 e2 6d 92 04 89'),
    ('vgatherdps %ymm10,16(%r8,%ymm4,4),%ymm9', 'x64_vgatherdps(mut_view(sec), X64_VEX_L256, REG_YMM9, REG_R8, REG_YMM4, 4u8, 16, REG_YMM10)', 'c4 42 2d 92 4c a0 10'),
    ('vgatherdpd %ymm15,(%r13,%xmm12,8),%ymm14', 'x64_vgatherdpd(mut_view(sec), X64_VEX_L256, REG_YMM14, REG_R13, REG_XMM12, 8u8, 0, REG_YMM15)', 'c4 02 85 92 74 e5 00'),

    # --- 6. FMA3 (`VFMADD213PS/PD/SS/SD`, `132`, `231`) ---
    ('vfmadd213ps %xmm2,%xmm1,%xmm0', 'x64_vfmadd213ps_rrr(mut_view(sec), X64_VEX_L128, REG_XMM0, REG_XMM1, REG_XMM2)', 'c4 e2 71 a8 c2'),
    ('vfmadd213ps %ymm2,%ymm1,%ymm0', 'x64_vfmadd213ps_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 a8 c2'),
    ('vfmadd213pd %ymm2,%ymm1,%ymm0', 'x64_vfmadd213pd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 f5 a8 c2'),
    ('vfmadd213pd %ymm15,%ymm14,%ymm13', 'x64_vfmadd213pd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM13, REG_YMM14, REG_YMM15)', 'c4 42 8d a8 ef'),
    ('vfmadd213ps 32(%rax),%ymm3,%ymm2', 'x64_vfmadd213ps_rrm(mut_view(sec), X64_VEX_L256, REG_YMM2, REG_YMM3, x64_mem_base_disp(REG_RAX, 32))', 'c4 e2 65 a8 50 20'),
    ('vfmadd213ss %xmm2,%xmm1,%xmm0', 'x64_vfmadd213ss_rrr(mut_view(sec), REG_XMM0, REG_XMM1, REG_XMM2)', 'c4 e2 71 a9 c2'),
    ('vfmadd213sd %xmm10,%xmm9,%xmm8', 'x64_vfmadd213sd_rrr(mut_view(sec), REG_XMM8, REG_XMM9, REG_XMM10)', 'c4 42 b1 a9 c2'),
    ('vfmadd132ps %ymm2,%ymm1,%ymm0', 'x64_vfmadd132ps_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 75 98 c2'),
    ('vfmadd231pd %ymm2,%ymm1,%ymm0', 'x64_vfmadd231pd_rrr(mut_view(sec), X64_VEX_L256, REG_YMM0, REG_YMM1, REG_YMM2)', 'c4 e2 f5 b8 c2'),

    # --- 7. Non-Temporal Streaming Stores, SFENCE & PREFETCH* ---
    ('movntdq %xmm0,(%rcx)', 'x64_movntdq_mr(mut_view(sec), x64_mem_base(REG_RCX), REG_XMM0)', '66 0f e7 01'),
    ('movntdq %xmm12,16(%r9)', 'x64_movntdq_mr(mut_view(sec), x64_mem_base_disp(REG_R9, 16), REG_XMM12)', '66 45 0f e7 61 10'),
    ('movntps %xmm1,(%rdx)', 'x64_movntps_mr(mut_view(sec), x64_mem_base(REG_RDX), REG_XMM1)', '0f 2b 0a'),
    ('movntpd %xmm8,(%r8)', 'x64_movntpd_mr(mut_view(sec), x64_mem_base(REG_R8), REG_XMM8)', '66 45 0f 2b 00'),
    ('vmovntdq %ymm0,(%rcx)', 'x64_vmovntdq_mr(mut_view(sec), X64_VEX_L256, x64_mem_base(REG_RCX), REG_YMM0)', 'c5 fd e7 01'),
    ('vmovntdq %ymm15,32(%r12)', 'x64_vmovntdq_mr(mut_view(sec), X64_VEX_L256, x64_mem_base_disp(REG_R12, 32), REG_YMM15)', 'c4 41 7d e7 7c 24 20'),
    ('vmovntps %ymm2,(%rax)', 'x64_vmovntps_mr(mut_view(sec), X64_VEX_L256, x64_mem_base(REG_RAX), REG_YMM2)', 'c5 fc 2b 10'),
    ('vmovntpd %xmm9,(%r10)', 'x64_vmovntpd_mr(mut_view(sec), X64_VEX_L128, x64_mem_base(REG_R10), REG_XMM9)', 'c4 41 79 2b 0a'),
    ('sfence', 'x64_sfence(mut_view(sec))', '0f ae f8'),
    ('prefetchnta (%rcx)', 'x64_prefetchnta(mut_view(sec), x64_mem_base(REG_RCX))', '0f 18 01'),
    ('prefetcht0 (%rcx)', 'x64_prefetcht0(mut_view(sec), x64_mem_base(REG_RCX))', '0f 18 09'),
    ('prefetcht1 64(%r8)', 'x64_prefetcht1(mut_view(sec), x64_mem_base_disp(REG_R8, 64))', '41 0f 18 50 40'),
    ('prefetcht2 128(%r14,%r15,2)', 'x64_prefetcht2(mut_view(sec), x64_mem_index_disp(REG_R14, REG_R15, 2u8, 128))', '43 0f 18 9c 7e 80 00 00 00'),
]

IMPORTS = [
    "REG_RAX", "REG_RCX", "REG_RDX", "REG_RSP", "REG_RBP",
    "REG_R8", "REG_R9", "REG_R10", "REG_R11", "REG_R12", "REG_R13", "REG_R14", "REG_R15",
    "REG_XMM0", "REG_XMM1", "REG_XMM2", "REG_XMM3", "REG_XMM4", "REG_XMM5", "REG_XMM7",
    "REG_XMM8", "REG_XMM9", "REG_XMM10", "REG_XMM11", "REG_XMM12", "REG_XMM13", "REG_XMM14", "REG_XMM15",
    "REG_YMM0", "REG_YMM1", "REG_YMM2", "REG_YMM3", "REG_YMM4", "REG_YMM5", "REG_YMM6", "REG_YMM7",
    "REG_YMM8", "REG_YMM9", "REG_YMM10", "REG_YMM11", "REG_YMM12", "REG_YMM13", "REG_YMM14", "REG_YMM15",
    "X64_VEX_L128", "X64_VEX_L256",
    "x64_mem_base", "x64_mem_base_disp", "x64_mem_index", "x64_mem_index_disp",
    "x64_pshufb_rr", "x64_pshufb_rm", "x64_pmulld_rr", "x64_pmulld_rm",
    "x64_pblendvb_rr", "x64_blendvps_rr", "x64_blendvpd_rr",
    "x64_ptest_rr", "x64_ptest_rm", "x64_pcmpeqq_rr",
    "x64_pmovsxbw_rr", "x64_pmovsxbd_rr", "x64_pmovsxbq_rr", "x64_pmovsxwd_rr", "x64_pmovsxwq_rr", "x64_pmovsxdq_rr",
    "x64_pmovzxbw_rr", "x64_pmovzxbd_rr", "x64_pmovzxbq_rr", "x64_pmovzxwd_rr", "x64_pmovzxwq_rr", "x64_pmovzxdq_rm",
    "x64_pminsd_rr", "x64_pminud_rr", "x64_pmaxsd_rr", "x64_pmaxud_rr",
    "x64_roundps_rri", "x64_roundps_rmi", "x64_roundpd_rri",
    "x64_blendps_rri", "x64_blendpd_rri", "x64_pblendw_rri",
    "x64_pinsrb_rri", "x64_pinsrd_rri", "x64_pinsrd_rmi", "x64_pinsrq_rri",
    "x64_pextrb_rri", "x64_pextrd_rri", "x64_pextrd_mri", "x64_pextrq_rri",
    "x64_insertps_rri",
    "x64_vzeroupper", "x64_vpaddd_rrr", "x64_vaddps_rrr", "x64_vaddpd_rrr",
    "x64_vsubps_rrr", "x64_vmulpd_rrr", "x64_vdivps_rrr", "x64_vsqrtpd_rr",
    "x64_vmovdqa_rr", "x64_vmovdqa_rm", "x64_vmovdqu_rm", "x64_vmovdqu_mr",
    "x64_vmovaps_rm", "x64_vmovups_mr", "x64_vpxor_rrr",
    "x64_vpmulld_rrr", "x64_vpshufb_rrr", "x64_vpermd_rrr", "x64_vpermq_rri",
    "x64_vpsllvd_rrr", "x64_vpsllvq_rrr", "x64_vpsrlvd_rrr", "x64_vpsrlvq_rrr", "x64_vpsravd_rrr",
    "x64_vblendvps_rrrr", "x64_vblendvpd_rrmr", "x64_vpblendvb_rrrr",
    "x64_vgatherdps", "x64_vgatherdpd",
    "x64_vfmadd213ps_rrr", "x64_vfmadd213ps_rrm", "x64_vfmadd213pd_rrr",
    "x64_vfmadd213ss_rrr", "x64_vfmadd213sd_rrr",
    "x64_vfmadd132ps_rrr", "x64_vfmadd231pd_rrr",
    "x64_movntdq_mr", "x64_movntps_mr", "x64_movntpd_mr",
    "x64_vmovntdq_mr", "x64_vmovntps_mr", "x64_vmovntpd_mr",
    "x64_sfence", "x64_prefetchnta", "x64_prefetcht0", "x64_prefetcht1", "x64_prefetcht2",
]


def gnu_check(tmp):
    as_exe = shutil.which("as")
    oc_exe = shutil.which("objcopy")
    if not as_exe or not oc_exe:
        return "error", ["GNU as / objcopy not on PATH (they are the oracle of this test)"]
    errs = []
    for i, (asm, _, exp) in enumerate(VECTORS):
        src = os.path.join(tmp, "v%d.s" % i)
        obj = os.path.join(tmp, "v%d.o" % i)
        binf = os.path.join(tmp, "v%d.bin" % i)
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(".text\n" + asm.replace("; ", "\n") + "\n")
        r = subprocess.run([as_exe, "--64", "-o", obj, src], capture_output=True, text=True)
        if r.returncode != 0:
            return "error", ["GNU as failed on `%s`: %s" % (asm, r.stderr.strip())]
        r = subprocess.run([oc_exe, "-O", "binary", "-j", ".text", obj, binf], capture_output=True, text=True)
        if r.returncode != 0:
            return "error", ["objcopy failed: " + r.stderr.strip()]
        with open(binf, "rb") as f:
            got = f.read()
        got = got.rstrip(b"\x90")
        g = " ".join("%02x" % b for b in got)
        if g != exp:
            errs.append("vector table drift for `%s`: GNU as gives %s, table says %s" % (asm, g, exp))
    return "checked", errs


def build_program(root):
    with open(os.path.join(HERE, "coff_stub.ax.in"), encoding="utf-8") as f:
        stub = f.read()
    with open(os.path.join(root, "compiler", "target", "x64", "encode.ax"), encoding="utf-8") as f:
        enc = f.read()
    out = [stub.rstrip("\n"), "", enc.rstrip("\n"), "", "module main", ""]
    out.append("use compiler.obj.coff.Section")
    for name in IMPORTS:
        out.append("use compiler.target.x64.encode." + name)
    out.append("")
    out.append("fn chk(sec: mut_view<Section>, idx: i64, exp: view<[u8]>) -> i64 {")
    out.append("    let n = len(exp);")
    out.append("    let mut bad = sec.bytes_len != n;")
    out.append("    let mut i: usize = 0;")
    out.append("    while !bad && i < n {")
    out.append("        if sec.buf[i] != exp[i] {")
    out.append("            bad = true;")
    out.append("        }")
    out.append("        i = i + 1;")
    out.append("    }")
    out.append("    sec.bytes_len = 0;")
    out.append("    if bad {")
    out.append('        print("FAIL vector ");')
    out.append("        print_int(idx);")
    out.append('        print("\\n");')
    out.append("        return 1i64;")
    out.append("    }")
    out.append("    0i64")
    out.append("}")
    out.append("")
    out.append("fn main() -> i32 {")
    out.append("    let mut sec = Section {")
    out.append("        bytes: 0 as *mut u8,")
    out.append("        bytes_len: 0,")
    out.append("        relocs_len: 0,")
    out.append("        buf: [0u8; 64],")
    out.append("    };")
    out.append("    let mut fail: i64 = 0i64;")
    for i, (asm, call, exp) in enumerate(VECTORS):
        bs = ", ".join("0x%su8" % b for b in exp.split())
        n = len(exp.split())
        out.append("    // " + asm)
        out.append("    " + call + ";")
        out.append("    let e%d: [%d]u8 = [%s];" % (i, n, bs))
        out.append("    fail = fail + chk(mut_view(sec), %di64, view(e%d));" % (i, i))
    out.append("    if fail != 0i64 {")
    out.append("        return 1;")
    out.append("    }")
    out.append('    print("OK encode_simd_vex %d\\n");' % len(VECTORS))
    out.append("    0")
    out.append("}")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) < 4:
        print("usage: encode_simd_vex.py <compiler> <root> <tmp>", file=sys.stderr)
        return 2
    compiler, root, tmp = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="encsimdvex_", dir=tmp)
    status, errs = gnu_check(work)
    for e in errs:
        print(e)
    if errs:
        return 1
    prog = os.path.join(work, "encode_simd_vex_main.ax")
    with open(prog, "w", encoding="utf-8", newline="\n") as f:
        f.write(build_program(root))
    std_root = os.path.join(root, "std")
    want = "OK encode_simd_vex %d\n" % len(VECTORS)
    r = subprocess.run([compiler, "run", "--interp", "--std-root", std_root, prog], capture_output=True)
    out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
    if r.returncode != 0 or out != want:
        print("interp: rc=%d stdout=%r stderr=%s" % (r.returncode, out, r.stderr.decode("utf-8", "replace")[:2000]))
        return 1
    for opt in ("-O0", "-O1"):
        exe = os.path.join(work, "encsimdvex%s.exe" % opt)
        r = subprocess.run([compiler, "build", opt, "--std-root", std_root, prog, "-o", exe], capture_output=True)
        if r.returncode != 0:
            print("build %s failed: %s" % (opt, r.stderr.decode("utf-8", "replace")[:2000]))
            return 1
        r = subprocess.run([exe], capture_output=True)
        out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        if r.returncode != 0 or out != want:
            print("native %s: rc=%d stdout=%r" % (opt, r.returncode, out))
            return 1
    print("ENCODE-SIMD-VEX PASS %d gnu_as=%s" % (len(VECTORS), status))
    return 0


if __name__ == "__main__":
    sys.exit(main())
