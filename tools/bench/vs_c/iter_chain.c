#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI int64_t sum_odds(int32_t n) {
    int64_t s = 0;
    for (int32_t v = 0; v < n; v++) if (v & 1) s += v * 3;
    return s;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(10000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += sum_odds(1000 + (int32_t)(r & 15));
    printf("%lld", (long long)total);
    return 0;
}
