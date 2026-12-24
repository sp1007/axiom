#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
typedef struct { int64_t *p; size_t len, cap; } Vec;
static NI void push(Vec *v, int64_t x) {
    if (v->len == v->cap) {
        v->cap = v->cap ? v->cap * 2 : 4;
        v->p = realloc(v->p, v->cap * sizeof *v->p);
        if (!v->p) abort();
    }
    v->p[v->len++] = x;
}
static NI int64_t fill_and_sum(int64_t seed) {
    Vec v = {0, 0, 0};
    for (int64_t i = 0; i < 1000; i++) push(&v, i ^ seed);
    int64_t s = 0;
    for (size_t k = 0; k < v.len; k++) s += v.p[k];
    free(v.p);
    return s;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(10000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += fill_and_sum(r & 255);
    printf("%lld", (long long)total);
    return 0;
}
