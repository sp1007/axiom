// C fixture for T066 (SPEC-80 AXS-ELFS-010..020): SysV AMD64 ABI test suite.
// Compiled with: clang --target=x86_64-linux-gnu -c -O1 -ffreestanding -fno-stack-protector -mno-red-zone c_abi.c -o c_abi.o
#include <stdint.h>

// 1..10 integer arguments
int64_t c_sum_i1(int64_t a) { return a; }
int64_t c_sum_i6(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f) {
    return a * 1 + b * 2 + c * 3 + d * 4 + e * 5 + f * 6;
}
int64_t c_sum_i10(int64_t a1, int64_t a2, int64_t a3, int64_t a4, int64_t a5,
                  int64_t a6, int64_t a7, int64_t a8, int64_t a9, int64_t a10) {
    return a1 + a2 * 2 + a3 * 3 + a4 * 4 + a5 * 5 +
           a6 * 6 + a7 * 7 + a8 * 8 + a9 * 9 + a10 * 10;
}

// 1..10 double arguments (XMM0..XMM7 + stack)
double c_sum_f10(double a1, double a2, double a3, double a4, double a5,
                 double a6, double a7, double a8, double a9, double a10) {
    return a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8 + a9 + a10;
}

// Mixed integer + float (independent GPR / XMM counters)
int64_t c_mixed_args(int64_t i1, double f1, int64_t i2, double f2,
                     int64_t i3, double f3, int64_t i4, double f4,
                     int64_t i5, int64_t i6, int64_t i7,
                     double f5, double f6, double f7, double f8, double f9) {
    int64_t isum = i1 + i2 + i3 + i4 + i5 + i6 + i7;
    double fsum = f1 + f2 + f3 + f4 + f5 + f6 + f7 + f8 + f9;
    return isum + (int64_t)fsum;
}

// Structs of 1 to 24 bytes in every SysV class
typedef struct { uint8_t a; } S1;
typedef struct { uint8_t a, b, c; } S3;
typedef struct { int32_t a; float b; } S8Mixed;      // INTEGER (mixed int + float in eightbyte 0)
typedef struct { int64_t lo, hi; } S16II;            // (INTEGER, INTEGER) -> RAX:RDX
typedef struct { double x, y; } S16FF;               // (SSE, SSE) -> XMM0:XMM1
typedef struct { int64_t a; double b; } S16IF;       // (INTEGER, SSE) -> RAX:XMM0
typedef struct { double a; int64_t b; } S16FI;       // (SSE, INTEGER) -> XMM0:RAX
typedef struct { int64_t a, b, c; } S24;             // MEMORY (sret in RDI -> RAX)

// Opaque value source: the compiler under test cannot fold a value that C returned.
double c_id_f(double x) { return x; }

// Pure-SSE single eightbyte: both floats travel in one XMM register.
typedef struct { float a, b; } S8FF;
int64_t c_take_s8ff(S8FF s) { return (int64_t)s.a * 100 + (int64_t)s.b; }
S8FF    c_ret_s8ff(float a, float b) { S8FF r = { a, b }; return r; }

// Real variadic callee: clang spills XMM registers only when AL is not zero (AXS-ELFS-019).
#include <stdarg.h>
double c_va_sum(int64_t n, ...) {
    va_list ap;
    va_start(ap, n);
    double s = 0;
    for (int64_t i = 0; i < n; i++) {
        s = s * 100 + va_arg(ap, double);
    }
    va_end(ap);
    return s;
}

int64_t c_take_s1(S1 s) { return (int64_t)s.a; }
int64_t c_take_s3(S3 s) { return (int64_t)s.a * 100 + (int64_t)s.b * 10 + (int64_t)s.c; }
int64_t c_take_s8m(S8Mixed s) { return (int64_t)s.a + (int64_t)s.b; }
int64_t c_take_s16ii(S16II s) { return s.lo + s.hi; }
double  c_take_s16ff(S16FF s) { return s.x + s.y; }
int64_t c_take_s16if(S16IF s) { return s.a + (int64_t)s.b; }
int64_t c_take_s16fi(S16FI s) { return (int64_t)s.a + s.b; }
int64_t c_take_s24(S24 s) { return s.a + s.b + s.c; }

S1      c_ret_s1(uint8_t a) { S1 r = { a }; return r; }
S3      c_ret_s3(uint8_t a, uint8_t b, uint8_t c) { S3 r = { a, b, c }; return r; }
S8Mixed c_ret_s8m(int32_t a, float b) { S8Mixed r = { a, b }; return r; }
S16II   c_ret_s16ii(int64_t a, int64_t b) { S16II r = { a, b }; return r; }
S16FF   c_ret_s16ff(double x, double y) { S16FF r = { x, y }; return r; }
S16IF   c_ret_s16if(int64_t a, double b) { S16IF r = { a, b }; return r; }
S16FI   c_ret_s16fi(double a, int64_t b) { S16FI r = { a, b }; return r; }
S24     c_ret_s24(int64_t a, int64_t b, int64_t c) { S24 r = { a, b, c }; return r; }

// Clobber caller-saved SysV registers (rdi, rsi, xmm6..xmm15) to verify Axiom caller saves live values.
int64_t c_clobber_regs(int64_t x) {
    int64_t r;
    __asm__ volatile(
        "mov %1, %%rax\n"
        "mov $0x55555555, %%rdi\n"
        "mov $0x66666666, %%rsi\n"
        "mov $0x77777777, %%rdx\n"
        "mov $0x88888888, %%rcx\n"
        "mov $0x99999999, %%r8\n"
        "mov $0xAAAAAAAA, %%r9\n"
        "mov $0xBBBBBBBB, %%r10\n"
        "mov $0xCCCCCCCC, %%r11\n"
        "xorps %%xmm6, %%xmm6\n"
        "xorps %%xmm7, %%xmm7\n"
        "xorps %%xmm8, %%xmm8\n"
        "xorps %%xmm9, %%xmm9\n"
        "xorps %%xmm10, %%xmm10\n"
        "xorps %%xmm11, %%xmm11\n"
        "xorps %%xmm12, %%xmm12\n"
        "xorps %%xmm13, %%xmm13\n"
        "xorps %%xmm14, %%xmm14\n"
        "xorps %%xmm15, %%xmm15\n"
        "add $10, %%rax\n"
        "mov %%rax, %0\n"
        : "=r"(r)
        : "r"(x)
        : "rax", "rdi", "rsi", "rdx", "rcx", "r8", "r9", "r10", "r11",
          "xmm6", "xmm7", "xmm8", "xmm9", "xmm10", "xmm11", "xmm12", "xmm13", "xmm14", "xmm15", "cc"
    );
    return r;
}

// Callback from C into Axiom `extern "C"` function, verifying callee-saved regs rbx, rbp, r12..r15 are preserved.
typedef int64_t (*cb_i10_t)(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t);
int64_t c_call_ax_cb(cb_i10_t cb) {
    register int64_t b1 __asm__("rbx") = 1111;
    register int64_t b2 __asm__("r12") = 2222;
    register int64_t b3 __asm__("r13") = 3333;
    register int64_t b4 __asm__("r14") = 4444;
    register int64_t b5 __asm__("r15") = 5555;
    int64_t res = cb(1, 2, 3, 4, 5, 6, 7, 8, 9, 10);
    __asm__ volatile("" : "+r"(b1), "+r"(b2), "+r"(b3), "+r"(b4), "+r"(b5));
    if (b1 != 1111 || b2 != 2222 || b3 != 3333 || b4 != 4444 || b5 != 5555) {
        return -9999;
    }
    return res + (b1 + b2 + b3 + b4 + b5) - 16665;
}

// Indirect function pointer getter
int64_t (*c_get_sum_i10_ptr(void))(int64_t, int64_t, int64_t, int64_t, int64_t,
                                   int64_t, int64_t, int64_t, int64_t, int64_t) {
    return c_sum_i10;
}

// C helper calling Axiom functions returning structs in each class.
extern S16II ax_ret_s16ii(int64_t a, int64_t b);
extern S16FF ax_ret_s16ff(double x, double y);
extern S16IF ax_ret_s16if(int64_t a, double b);
extern S16FI ax_ret_s16fi(double a, int64_t b);
extern S24   ax_ret_s24(int64_t a, int64_t b, int64_t c);

int64_t c_check_ax_rets(void) {
    S16II ii = ax_ret_s16ii(100, 23);
    if (ii.lo != 100 || ii.hi != 23) return -1;
    S16FF ff = ax_ret_s16ff(3.0, 4.0);
    if ((int64_t)(ff.x + ff.y) != 7) return -2;
    S16IF ifv = ax_ret_s16if(40, 2.0);
    if (ifv.a != 40 || (int64_t)ifv.b != 2) return -3;
    S16FI fiv = ax_ret_s16fi(5.0, 6);
    if ((int64_t)fiv.a != 5 || fiv.b != 6) return -4;
    S24 s24 = ax_ret_s24(10, 20, 30);
    if (s24.a != 10 || s24.b != 20 || s24.c != 30) return -5;
    return 0;
}

// Variadic AL check (AXS-ELFS-019): verifies AL holds exact count of XMM registers used.
#include <stdarg.h>
int64_t c_check_variadic_al(int64_t expected_al, double a, double b, double c, ...) {
    uint64_t al_val = 0;
    __asm__ volatile("movzbq %%al, %0" : "=r"(al_val));
    if ((int64_t)al_val != expected_al) {
        return -100 - (int64_t)al_val;
    }
    return (int64_t)(a + b + c);
}
