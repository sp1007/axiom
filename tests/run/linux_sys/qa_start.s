# T651 QA additions to start.s.

# qa_registers(): call syscall0..syscall6 with a known value in every register the Axiom convention preserves
# (rbx, rbp, rdi, rsi, r12-r15, xmm6-xmm15) and return the number of wrong values and results.
.bss
.balign 8
qa_errors:  .skip 8
qa_entry:   .skip 8
qa_count:   .skip 8

.text
.macro QA_SET reg, n
    mov \reg, 0x5A5A0000 + \n
.endm
.macro QA_SAME reg, n
    cmp \reg, 0x5A5A0000 + \n
    je 9f
    inc qword ptr [rip + qa_errors]
9:
.endm

.globl qa_registers
qa_registers:
    push rbx
    push rbp
    push rdi
    push rsi
    push r12
    push r13
    push r14
    push r15
    sub rsp, 232
    .irp n, 6,7,8,9,10,11,12,13,14,15
    movups [rsp + 64 + (\n - 6) * 16], xmm\n
    .endr
    mov qword ptr [rip + qa_errors], 0
    .irp call, syscall0,syscall1,syscall2,syscall3,syscall4,syscall5,syscall6
    lea rax, [rip + \call]
    mov [rip + qa_entry], rax
    call qa_one
    .endr
    mov rax, [rip + qa_errors]
    .irp n, 6,7,8,9,10,11,12,13,14,15
    movups xmm\n, [rsp + 64 + (\n - 6) * 16]
    .endr
    add rsp, 232
    pop r15
    pop r14
    pop r13
    pop r12
    pop rsi
    pop rdi
    pop rbp
    pop rbx
    ret

# getppid ignores its arguments, so one body serves every wrapper.
qa_one:
    sub rsp, 72
    mov eax, 110
    syscall
    mov [rsp + 64], rax
    QA_SET rbx, 1
    QA_SET rbp, 2
    QA_SET rdi, 3
    QA_SET rsi, 4
    QA_SET r12, 5
    QA_SET r13, 6
    QA_SET r14, 7
    QA_SET r15, 8
    .irp n, 6,7,8,9,10,11,12,13,14,15
    mov eax, 0x1000 + \n
    movq xmm\n, rax
    .endr
    mov ecx, 110
    mov edx, 21
    mov r8d, 22
    mov r9d, 23
    mov qword ptr [rsp + 32], 24
    mov qword ptr [rsp + 40], 25
    mov qword ptr [rsp + 48], 26
    call qword ptr [rip + qa_entry]
    cmp rax, [rsp + 64]
    je 1f
    inc qword ptr [rip + qa_errors]
1:
    QA_SAME rbx, 1
    QA_SAME rbp, 2
    QA_SAME rdi, 3
    QA_SAME rsi, 4
    QA_SAME r12, 5
    QA_SAME r13, 6
    QA_SAME r14, 7
    QA_SAME r15, 8
    .irp n, 6,7,8,9,10,11,12,13,14,15
    movq rax, xmm\n
    cmp rax, 0x1000 + \n
    je 2f
    inc qword ptr [rip + qa_errors]
2:
    .endr
    add rsp, 72
    ret

# qa_catch_alarm(): count SIGALRM, without SA_RESTART, so that a blocked call returns EINTR.
.globl qa_catch_alarm
qa_catch_alarm:
    push rdi
    push rsi
    sub rsp, 40
    lea rax, [rip + qa_handler]
    mov [rsp], rax
    mov qword ptr [rsp + 8], 0x4000000      # SA_RESTORER
    lea rax, [rip + qa_restore]
    mov [rsp + 16], rax
    mov qword ptr [rsp + 24], 0
    mov eax, 13                             # rt_sigaction
    mov edi, 14
    mov rsi, rsp
    xor edx, edx
    mov r10d, 8
    syscall
    add rsp, 40
    pop rsi
    pop rdi
    ret
qa_handler:
    inc qword ptr [rip + qa_count]
    ret
qa_restore:
    mov eax, 15                             # rt_sigreturn
    syscall

.globl qa_alarms
qa_alarms:
    mov rax, [rip + qa_count]
    ret

.section .note.GNU-stack,"",@progbits
