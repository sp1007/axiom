#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
// Open addressing, linear probing, grows at 3/4 load: the plain table a C programmer writes.
typedef struct { uint32_t *k, *v; uint8_t *used; size_t cap, len; } Map;
static uint32_t h32(uint32_t x) { x ^= x >> 16; x *= 0x85ebca6bu; x ^= x >> 13; x *= 0xc2b2ae35u; return x ^ (x >> 16); }
static NI void put(Map *m, uint32_t k, uint32_t v);
static void grow(Map *m) {
    Map n = {0};
    n.cap = m->cap ? m->cap * 2 : 8;
    n.k = malloc(n.cap * 4); n.v = malloc(n.cap * 4); n.used = calloc(n.cap, 1);
    for (size_t i = 0; i < m->cap; i++) if (m->used[i]) put(&n, m->k[i], m->v[i]);
    free(m->k); free(m->v); free(m->used);
    *m = n;
}
static NI void put(Map *m, uint32_t k, uint32_t v) {
    if ((m->len + 1) * 4 > m->cap * 3) grow(m);
    size_t i = h32(k) & (m->cap - 1);
    while (m->used[i] && m->k[i] != k) i = (i + 1) & (m->cap - 1);
    if (!m->used[i]) { m->used[i] = 1; m->k[i] = k; m->len++; }
    m->v[i] = v;
}
static NI int get(const Map *m, uint32_t k, uint32_t *out) {
    size_t i = h32(k) & (m->cap - 1);
    while (m->used[i]) { if (m->k[i] == k) { *out = m->v[i]; return 1; } i = (i + 1) & (m->cap - 1); }
    return 0;
}
static NI int64_t run(uint32_t seed) {
    Map m = {0};
    for (uint32_t i = 0; i < 1000; i++) put(&m, i * 17 + seed, i);
    int64_t s = 0;
    for (uint32_t i = 0; i < 2000; i++) { uint32_t v; if (get(&m, i * 17 + seed, &v)) s += v; }
    free(m.k); free(m.v); free(m.used);
    return s;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(1500), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += run((uint32_t)(r & 15));
    printf("%lld", (long long)total);
    return 0;
}
