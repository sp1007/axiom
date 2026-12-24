#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI void clear(uint8_t *b) {
    for (size_t i = 0; i < 4096; i++) b[i] = 0;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(20000), sum = 0;
    static uint8_t b[4096];
    for (int64_t r = 0; r < rounds; r++) { clear(b); b[r & 4095] = 1; sum += b[7]; }
    printf("%lld", (long long)sum);
    return 0;
}
