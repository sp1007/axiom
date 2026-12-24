#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
static NI int64_t escape(double cx, double cy) {
    double x = 0, y = 0;
    int64_t i;
    for (i = 0; i < 100; i++) {
        double x2 = x * x, y2 = y * y;
        if (x2 + y2 > 4.0) return i;
        y = 2.0 * x * y + cy;
        x = x2 - y2 + cx;
    }
    return i;
}
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(60000), total = 0;
    for (int64_t r = 0; r < rounds; r++) total += escape((double)(r % 200) * 0.015 - 2.0, (double)((r / 200) % 200) * 0.01 - 1.0);
    printf("%lld", (long long)total);
    return 0;
}
