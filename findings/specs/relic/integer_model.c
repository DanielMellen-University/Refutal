/*
 * Standalone Relic arithmetic guard model. The three helpers below are
 * copied verbatim from runtime/c/rl_ops.c at Relic 2c82070d (lines 19-38).
 * Copyright (c) 2026 Daniel Mellen; see RELIC-LICENSE.txt.
 * The expectations are authored fixtures, not a whole-runtime proof.
 */
#include <assert.h>
#include <limits.h>
#include <stddef.h>

/* int overflow is an error, as on the host. */
static int add_ovf(long long x, long long y, long long *r) {
    if ((y > 0 && x > LLONG_MAX - y) || (y < 0 && x < LLONG_MIN - y)) return 1;
    *r = x + y;
    return 0;
}
static int sub_ovf(long long x, long long y, long long *r) {
    if ((y < 0 && x > LLONG_MAX + y) || (y > 0 && x < LLONG_MIN + y)) return 1;
    *r = x - y;
    return 0;
}
static int mul_ovf(long long x, long long y, long long *r) {
    if (x == 0 || y == 0) { *r = 0; return 0; }
    if (x == -1) { if (y == LLONG_MIN) return 1; *r = -y; return 0; }
    if (y == -1) { if (x == LLONG_MIN) return 1; *r = -x; return 0; }
    if (x > 0 ? (y > 0 ? x > LLONG_MAX / y : y < LLONG_MIN / x)
              : (y > 0 ? x < LLONG_MIN / y : x < LLONG_MAX / y)) return 1;
    *r = x * y;
    return 0;
}

struct example {
    long long x, y, result;
    int overflow;
};

static void check_examples(
    int (*compute)(long long, long long, long long *),
    const struct example *examples,
    size_t count
) {
    for (size_t i = 0; i < count; ++i) {
        const struct example e = examples[i];
        long long out = 17;
        int status = compute(e.x, e.y, &out);
        assert(status == e.overflow);
        assert(out == (e.overflow ? 17 : e.result));
    }
}

int main(void) {
    static const struct example addition[] = {
        { 4, -9, -5, 0 },
        { LLONG_MAX, 0, LLONG_MAX, 0 },
        { LLONG_MIN, 0, LLONG_MIN, 0 },
        { LLONG_MAX, 1, 0, 1 },
        { LLONG_MIN, -1, 0, 1 },
    };
    static const struct example subtraction[] = {
        { 4, -9, 13, 0 },
        { LLONG_MIN, LLONG_MIN, 0, 0 },
        { LLONG_MAX, LLONG_MAX, 0, 0 },
        { LLONG_MIN, 1, 0, 1 },
        { LLONG_MAX, -1, 0, 1 },
    };
    static const struct example multiplication[] = {
        { -3, -4, 12, 0 },
        { -3, 4, -12, 0 },
        { LLONG_MIN, 0, 0, 0 },
        { LLONG_MAX, 1, LLONG_MAX, 0 },
        { LLONG_MAX, 2, 0, 1 },
        { LLONG_MIN, -1, 0, 1 },
        { -1, LLONG_MIN, 0, 1 },
    };
    check_examples(add_ovf, addition, sizeof addition / sizeof addition[0]);
    check_examples(sub_ovf, subtraction, sizeof subtraction / sizeof subtraction[0]);
    check_examples(mul_ovf, multiplication, sizeof multiplication / sizeof multiplication[0]);
    return 0;
}
