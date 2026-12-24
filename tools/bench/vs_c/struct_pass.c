#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#define NI __attribute__((noinline))
#define ROUNDS_ARG(d) (argc > 1 ? atoll(argv[1]) : (d))
typedef struct { int64_t x, y, z; } Vec3;
static NI Vec3 add(Vec3 a, Vec3 b) { return (Vec3){a.x + b.x, a.y + b.y, a.z + b.z}; }
static NI Vec3 mask(Vec3 a) { return (Vec3){a.x & 65535, a.y & 65535, a.z & 65535}; }
int main(int argc, char **argv) {
    int64_t rounds = ROUNDS_ARG(5000000);
    Vec3 p = {1, 2, 3};
    for (int64_t r = 0; r < rounds; r++) p = mask(add(p, (Vec3){r, 1, p.x}));
    printf("%lld", (long long)(p.x + p.y + p.z));
    return 0;
}
