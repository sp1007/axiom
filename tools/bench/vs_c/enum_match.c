#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
typedef struct { enum { ADD, XOR, SHL, KEEP } tag; int64_t k; } Op;
static NI int64_t step(Op op, int64_t x) {
    switch (op.tag) {
    case ADD: return (x + op.k) & 1048575;
    case XOR: return x ^ op.k;
    case SHL: return (x << op.k) & 1048575;
    default: return x;
    }
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(1000000), x = 1;
    static const Op ops[8] = {{ADD, 3}, {XOR, 85}, {SHL, 1}, {KEEP, 0}, {ADD, 1001}, {SHL, 2}, {XOR, 7}, {ADD, 5}};
    for (int64_t r = 0; r < rounds; r++) for (int i = 0; i < 8; i++) x = step(ops[i], x);
    printf("%lld", (long long)x);
    return 0;
}
