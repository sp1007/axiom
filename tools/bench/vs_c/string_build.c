#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
#include <string.h>
typedef struct { char *p; size_t len, cap; } Str;
static void reserve(Str *s, size_t need) {
    if (need <= s->cap) return;
    size_t cap = s->cap ? s->cap * 2 : 8;
    if (cap < need) cap = need;
    s->p = realloc(s->p, cap);
    if (!s->p) abort();
    s->cap = cap;
}
static NI void push_char(Str *s, uint32_t c) {
    char b[4];
    size_t n;
    if (c < 0x80) { b[0] = (char)c; n = 1; }
    else if (c < 0x800) { b[0] = (char)(0xC0 | c >> 6); b[1] = (char)(0x80 | (c & 63)); n = 2; }
    else if (c < 0x10000) { b[0] = (char)(0xE0 | c >> 12); b[1] = (char)(0x80 | (c >> 6 & 63)); b[2] = (char)(0x80 | (c & 63)); n = 3; }
    else { b[0] = (char)(0xF0 | c >> 18); b[1] = (char)(0x80 | (c >> 12 & 63)); b[2] = (char)(0x80 | (c >> 6 & 63)); b[3] = (char)(0x80 | (c & 63)); n = 4; }
    reserve(s, s->len + n);
    for (size_t i = 0; i < n; i++) s->p[s->len + i] = b[i];
    s->len += n;
}
static NI void push_str(Str *s, const Str *o) { reserve(s, s->len + o->len); memcpy(s->p + s->len, o->p, o->len); s->len += o->len; }
static NI int64_t build(int64_t seed) {
    Str out = {0};
    for (int line = 0; line < 20; line++) {
        Str piece = {0};
        for (int64_t i = 0; i < 50; i++) push_char(&piece, (i + seed) % 7 == 0 ? ' ' : 'x');
        push_str(&out, &piece);
        free(piece.p);
    }
    int64_t n = (int64_t)out.len;
    free(out.p);
    return n;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(3000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += build(r);
    printf("%lld", (long long)total);
    return 0;
}
