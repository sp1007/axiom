#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
#define W 128
#define H 72
typedef struct { float r, g, b; } Color;
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(2000);
    Color *px = malloc(W * H * sizeof(Color));
    Color *out = malloc(W * H * sizeof(Color));
    for (int i = 0; i < W * H; i++) px[i] = (Color){(i % 251) * 0.004f, (i % 241) * 0.004f, (i % 231) * 0.004f};
    int64_t total = 0;
    for (int64_t round = 0; round < rounds; round++) {
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            float sr = 0, sg = 0, sb = 0;
            for (int k = -4; k <= 4; k++) {
                int cx = x + k < 0 ? 0 : (x + k >= W ? W - 1 : x + k);
                Color c = px[y * W + cx];
                sr += c.r; sg += c.g; sb += c.b;
            }
            out[y * W + x] = (Color){sr * 0.11111111f, sg * 0.11111111f, sb * 0.11111111f};
        }
        Color c = out[(round % 97) * 89];
        total += (int64_t)((c.r + c.g + c.b) * 1000.0f);
    }
    printf("%lld", (long long)total);
    return 0;
}
