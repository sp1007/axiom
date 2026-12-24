#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI int64_t fib(int64_t n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(30), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += fib(24 + (r & 1));
    printf("%lld", (long long)total);
    return 0;
}
