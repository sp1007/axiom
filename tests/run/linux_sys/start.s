# T651 test start file (ADR-0068 recipe), used until the compiler's own ELF `_start` (T066b) exists.
# It does what AXS-ELFS-033 / -054 / -055 require of `_start` and the runtime stubs, for the Axiom register convention
# (the Win64 one, ADR-0068 D2): store the entry RSP, switch to a 64 MiB stack, call main, exit_group with its result.
.intel_syntax noprefix
.text
.globl _start
_start:
    xor ebp, ebp
    mov [rip + STACK0], rsp
    mov eax, 9                      # mmap
    xor edi, edi
    mov esi, 0x4000000
    mov edx, 3
    mov r10d, 0x20022               # MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK
    mov r8, -1
    xor r9d, r9d
    syscall
    lea rsp, [rax + 0x4000000 - 64] # 16-byte aligned, home area reserved
    call main
    mov edi, eax
    mov eax, 231                    # exit_group
    syscall
    ud2

# axiom_panic(rcx = message, rdx = length): message to stderr, exit 101.
.globl axiom_panic
axiom_panic:
    mov rsi, rcx
    mov edi, 2
    mov eax, 1
    syscall
    mov edi, 101
    mov eax, 231
    syscall
    ud2

# __ax_host_print(rcx = address of { ptr, len }). Preserves rdi and rsi (callee-saved in the Axiom convention).
.globl __ax_host_print
__ax_host_print:
    push rdi
    push rsi
    mov rsi, [rcx]
    mov rdx, [rcx + 8]
    mov edi, 1
    mov eax, 1
    syscall
    pop rsi
    pop rdi
    ret

# __ax_host_print_int(rcx = signed 64-bit value).
.globl __ax_host_print_int
__ax_host_print_int:
    push rdi
    push rsi
    sub rsp, 40
    mov rax, rcx
    lea rsi, [rsp + 40]
    mov r8, 10
    test rax, rax
    jns 1f
    neg rax
1:
    xor edx, edx
    div r8
    add dl, '0'
    dec rsi
    mov [rsi], dl
    test rax, rax
    jne 1b
    test rcx, rcx
    jns 2f
    dec rsi
    mov byte ptr [rsi], '-'
2:
    lea rdx, [rsp + 40]
    sub rdx, rsi
    mov edi, 1
    mov eax, 1
    syscall
    add rsp, 40
    pop rsi
    pop rdi
    ret

.section .note.GNU-stack,"",@progbits
