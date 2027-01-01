#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
#define W 128
#define H 72
typedef struct { float r, g, b; } Color;
static float clamp01(float v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(2000);
    Color *px = malloc(W * H * sizeof(Color));
    for (int i = 0; i < W * H; i++) px[i] = (Color){(i % 251) * 0.004f, (i % 241) * 0.004f, (i % 231) * 0.004f};
    int64_t total = 0;
    for (int64_t round = 0; round < rounds; round++) {
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            Color c = px[y * W + x];
            float dx = (x - 64.0f) * 0.01f, dy = (y - 36.0f) * 0.01f;
            float t = clamp01(0.5f - (dx * dx + dy * dy));
            px[y * W + x] = (Color){c.r + (0.10f - c.r) * t, c.g + (0.12f - c.g) * t, c.b + (0.30f - c.b) * t};
        }
        Color c = px[(round % 97) * 89];
        total += (int64_t)((c.r + c.g + c.b) * 1000.0f);
    }
    printf("%lld", (long long)total);
    return 0;
}
