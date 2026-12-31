/* Caller-side ABI probes for T654a. Compile per target, e.g.:
 *   clang -target aarch64-linux-gnu -O1 -S abi_clang_probe.c -o -
 * Targets: aarch64-linux-gnu, arm64-apple-macos, riscv64-linux-gnu,
 * x86_64-pc-windows-msvc, x86_64-linux-gnu. Relevant output lines and
 * the values read from them are stored in abi_clang_oracle.txt.
 * Every callee is prototyped so no default argument promotion applies. */
typedef struct { long a; } S8;
typedef struct { long a; long b; } S16;
typedef struct { long a; long b; long c; } S24;
typedef struct { double a; double b; } HFA2;
typedef struct { float a; float b; } FF;
typedef struct { double a; long b; } DL;
typedef float V128 __attribute__((vector_size(16)));
typedef double M128d __attribute__((vector_size(16)));

extern long e1(long, long, long, long, long, long, long, S8);
long c1(void) { S8 s = {11}; return e1(1, 2, 3, 4, 5, 6, 7, s); }

extern long e2(long, long, long, long, long, long, long, S16, long);
long c2(void) { S16 s = {11, 22}; return e2(1, 2, 3, 4, 5, 6, 7, s, 99); }

extern double e2h(double, double, double, double, double, double, double, HFA2, double);
double c2h(void) { HFA2 h = {1.5, 2.5}; return e2h(1, 2, 3, 4, 5, 6, 7, h, 9); }

extern long e2p(long, __int128);
long c2p(void) { return e2p(5, (__int128)123456789); }

extern long e3(long, long, long, long, long, long, long, S16, long);
long c3(void) { S16 s = {11, 22}; return e3(1, 2, 3, 4, 5, 6, 7, s, 99); }

extern long e3f(FF, long);
long c3f(void) { FF s = {1.5f, 2.5f}; return e3f(s, 99); }

extern long e3m(DL, long);
long c3m(void) { DL s = {1.5, 22}; return e3m(s, 99); }

extern long e3o(double, double, double, double, double, double, double, FF, long);
long c3o(void) { FF s = {1.5f, 2.5f}; return e3o(1, 2, 3, 4, 5, 6, 7, s, 99); }

extern long e4s(double, double, double, double, double, double, double, double, S24, V128, double);
long c4s(void) { S24 s = {1, 2, 3}; V128 v = {1.f, 2.f, 3.f, 4.f}; return e4s(1, 2, 3, 4, 5, 6, 7, 8, s, v, 9); }

extern long e4a(double, double, double, double, double, double, double, FF, V128, double);
long c4a(void) { FF h = {1.5f, 2.5f}; V128 v = {1.f, 2.f, 3.f, 4.f}; return e4a(1, 2, 3, 4, 5, 6, 7, h, v, 9); }

extern long e5(M128d, long);
long c5(void) { M128d v = {1., 2.}; return e5(v, 99); }

extern long e5s(long, long, long, long, M128d, long);
long c5s(void) { M128d v = {1., 2.}; return e5s(1, 2, 3, 4, v, 99); }

extern long e6(long, long, long, long, long, long, long, long, char, short, int, long);
long c6(void) { return e6(1, 2, 3, 4, 5, 6, 7, 8, (char)9, (short)10, 11, 99); }

extern long e6f(double, double, double, double, double, double, double, double, float, FF);
long c6f(void) { FF h = {1.5f, 2.5f}; return e6f(1, 2, 3, 4, 5, 6, 7, 8, 9.5f, h); }
