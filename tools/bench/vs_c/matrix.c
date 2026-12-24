#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
#define N 32
static NI void mul(const int64_t *a, const int64_t *b, int64_t *c) {
    for (size_t i = 0; i < N; i++)
        for (size_t j = 0; j < N; j++) {
            int64_t s = 0;
            for (size_t k = 0; k < N; k++) s += a[i * N + k] * b[k * N + j];
            c[i * N + j] = s;
        }
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(800), total = 0;
    static int64_t a[1024], b[1024], c[1024];
    for (size_t i = 0; i < 1024; i++) { a[i] = (int64_t)((i * 7) & 31); b[i] = (int64_t)((i * 13) & 63); }
    for (int64_t r = 0; r < rounds; r++) { a[r & 1023] = r & 31; mul(a, b, c); total += c[(r * 5) & 1023]; }
    printf("%lld", (long long)total);
    return 0;
}
