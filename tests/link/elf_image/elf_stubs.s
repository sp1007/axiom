# GNU as source of the byte tables of compiler/elf/start.ax (T066b). elf_image_oracle.py assembles it and compares
# every routine with the bytes in a linked image; the zero relocation fields and the imm64 are masked.
.intel_syntax noprefix
.text
start_head:
    xor ebp, ebp
    cld
start_store:
    mov qword ptr [rip + 0x0], rsp
start_body:
    movabs r13, 0x1122334455667788
    push 0
    push 0
    push 0
    push 1
    mov eax, 13
    mov edi, 13
    mov rsi, rsp
    xor edx, edx
    mov r10d, 8
    syscall
    add rsp, 32
    xor edi, edi
    mov rsi, r13
    mov edx, 3
    mov r10d, 0x24022
    mov r8, -1
    xor r9d, r9d
    mov eax, 9
    syscall
    cmp rax, -4095
    jae start_fail
    mov r12, rax
    mov rdi, rax
    mov esi, 4096
    xor edx, edx
    mov eax, 10
    syscall
    test rax, rax
    jnz start_fail
    lea rsp, [r12 + r13]
    sub rsp, 32
    .byte 0xE8, 0, 0, 0, 0
    mov edi, eax
    mov eax, 231
    syscall
    ud2
start_fail:
    mov eax, 1
    mov edi, 2
    .byte 0x48, 0x8D, 0x35, 0, 0, 0, 0
    mov edx, 36
    syscall
    mov edi, 101
    mov eax, 231
    syscall
    ud2
start_end:

panic:
    push rbx
    push r12
    sub rsp, 40
    mov rbx, rcx
    mov r12, rdx
    mov rsi, rcx
1:  test rdx, rdx
    jz 2f
    mov eax, 1
    mov edi, 2
    syscall
    cmp rax, -4
    je 1b
    test rax, rax
    jle 2f
    add rsi, rax
    sub rdx, rax
    jmp 1b
2:  .byte 0x48, 0x8B, 0x05, 0, 0, 0, 0
    test rax, rax
    jz 3f
    mov rcx, rbx
    mov rdx, r12
    call rax
3:  mov edi, 101
    mov eax, 231
    syscall
    ud2
panic_end:

print:
    push rdi
    push rsi
    mov rsi, qword ptr [rcx]
    mov rdx, qword ptr [rcx + 8]
1:  test rdx, rdx
    jz 2f
    mov eax, 1
    mov edi, 1
    syscall
    cmp rax, -4
    je 1b
    test rax, rax
    jle 2f
    add rsi, rax
    sub rdx, rax
    jmp 1b
2:  pop rsi
    pop rdi
    ret
print_end:

printint:
    push rdi
    push rsi
    sub rsp, 32
    mov rax, rcx
    lea rsi, [rsp + 32]
    mov r8d, 10
    test rax, rax
    jns 1f
    neg rax
1:  xor edx, edx
    div r8
    add dl, 48
    dec rsi
    mov byte ptr [rsi], dl
    test rax, rax
    jnz 1b
    test rcx, rcx
    jns 2f
    dec rsi
    mov byte ptr [rsi], 45
2:  lea rdx, [rsp + 32]
    sub rdx, rsi
3:  test rdx, rdx
    jz 4f
    mov eax, 1
    mov edi, 1
    syscall
    cmp rax, -4
    je 3b
    test rax, rax
    jle 4f
    add rsi, rax
    sub rdx, rax
    jmp 3b
4:  add rsp, 32
    pop rsi
    pop rdi
    ret
printint_end:

hookset:
    mov rax, rcx
    .byte 0x48, 0x87, 0x05, 0, 0, 0, 0
    ret
hookset_end:
