#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static int64_t body(int64_t x, int64_t k) { return (x ^ k) + 1; }
static NI int64_t fold(int64_t n, int64_t k) {
    int64_t s = 0;
    for (int64_t i = 0; i < n; i++) s += body(i, k);
    return s;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(10000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += fold(1000, r & 7);
    printf("%lld", (long long)total);
    return 0;
}
