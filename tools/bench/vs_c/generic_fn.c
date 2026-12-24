#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static int better(int64_t a, int64_t b) { return a > b; }
static int64_t pick(int64_t a, int64_t b) { return better(a, b) ? a : b; }
static NI int64_t largest(int64_t seed) {
    int64_t m = 0;
    for (int64_t i = 0; i < 1000; i++) m = pick(m, (i * 7919 + seed) & 65535);
    return m;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(10000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += largest(r);
    printf("%lld", (long long)total);
    return 0;
}
