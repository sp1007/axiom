#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI uint32_t digits(uint32_t n, uint32_t d) {
    uint32_t x = n, s = 0;
    while (x > 0) { s += x % 10; x /= 10; }
    return s + (n >> 3) % d;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(500000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += digits((uint32_t)(r * 7919), (uint32_t)(r & 15) + 1);
    printf("%lld", (long long)total);
    return 0;
}
