#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI void sort(int32_t *a) {
    for (size_t i = 1; i < 64; i++) {
        int32_t key = a[i];
        size_t j = i;
        while (j > 0 && a[j - 1] > key) { a[j] = a[j - 1]; j--; }
        a[j] = key;
    }
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(10000), total = 0;
    int32_t a[64];
    for (int64_t r = 0; r < rounds; r++) {
        for (int i = 0; i < 64; i++) a[i] = (int32_t)((i * (int64_t)7919 + r * 31) & 1023);
        sort(a);
        total += a[0] + a[31] * 2 + a[63];
    }
    printf("%lld", (long long)total);
    return 0;
}
