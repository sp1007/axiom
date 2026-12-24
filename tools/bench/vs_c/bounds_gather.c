#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI int64_t gather(const int64_t *a, const uint32_t *ix) {
    int64_t s = 0;
    for (size_t i = 0; i < 1024; i++) {
        size_t k = ix[i];
        if (k >= 1024) abort();
        s += a[k];
    }
    return s;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(40000), total = 0;
    static int64_t a[1024];
    static uint32_t ix[1024];
    for (size_t i = 0; i < 1024; i++) { a[i] = (int64_t)i * 3; ix[i] = (uint32_t)((i * 37 + 11) & 1023); }
    for (int64_t r = 0; r < rounds; r++) { a[r & 1023] = r & 255; total += gather(a, ix) & 65535; }
    printf("%lld", (long long)total);
    return 0;
}
