#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI int64_t sum(const int32_t *a) {
    int64_t s = 0;
    for (size_t i = 0; i < 1024; i++) s += a[i];
    return s;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(40000), total = 0;
    static int32_t a[1024];
    for (int i = 0; i < 1024; i++) a[i] = i * 7 - 500;
    for (int64_t r = 0; r < rounds; r++) { a[r & 1023] = (int32_t)(r & 255); total += sum(a) & 65535; }
    printf("%lld", (long long)total);
    return 0;
}
