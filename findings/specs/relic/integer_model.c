/*
 * Standalone Relic arithmetic guard model. The three helpers below are
 * copied verbatim from runtime/c/rl_ops.c at Relic 2c82070d (lines 19-38).
 * Copyright (c) 2026 Daniel Mellen; see RELIC-LICENSE.txt.
 *
 * Default entry point is the CBMC harness: nondeterministic operands
 * checked against independent overflow predicates (sign and magnitude
 * formulations, not the helpers' own comparisons). Building with
 * -DREFUTAL_NATIVE_FIXTURE=1 selects the authored fixture tables
 * instead, for a native compiler with no model checker. The fixtures
 * are examples only, not a whole-runtime proof.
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

/*
 * Independent overflow predicates. All three compare operand
 * magnitudes against the result limit for the result sign, in
 * unsigned arithmetic that never wraps: every subtraction below is
 * limit minus a magnitude no larger than the limit, so the
 * configured unsigned-overflow check has nothing to flag in the
 * predicates themselves. None of them restates the corresponding
 * helper's comparisons.
 */
static unsigned long long magnitude(long long v) {
    return v < 0 ? (unsigned long long)(-(v + 1)) + 1u
                 : (unsigned long long)v;
}
static unsigned long long result_limit(int negative) {
    return (unsigned long long)LLONG_MAX + (negative ? 1u : 0u);
}
static int magnitudes_exceed(unsigned long long ax, unsigned long long ay,
                             unsigned long long limit) {
    if (ay > limit) return 1;
    return ax > limit - ay;
}
static int add_overflows(long long x, long long y) {
    if ((x < 0) != (y < 0)) return 0;
    return magnitudes_exceed(magnitude(x), magnitude(y), result_limit(x < 0));
}
static int sub_overflows(long long x, long long y) {
    if ((x < 0) == (y < 0)) return 0;
    return magnitudes_exceed(magnitude(x), magnitude(y), result_limit(x < 0));
}
static int mul_overflows(long long x, long long y) {
    unsigned long long limit = (unsigned long long)LLONG_MAX
        + ((x < 0) != (y < 0) ? 1u : 0u);
    unsigned long long ax = magnitude(x);
    unsigned long long ay = magnitude(y);
    return ax != 0 && ay > limit / ax;
}

#ifdef REFUTAL_NATIVE_FIXTURE

struct example {
    long long x, y, result;
    int overflow;
};

static void check_examples(
    int (*compute)(long long, long long, long long *),
    int (*overflows)(long long, long long),
    const struct example *examples,
    size_t count
) {
    for (size_t i = 0; i < count; ++i) {
        const struct example e = examples[i];
        long long out = 17;
        int status = compute(e.x, e.y, &out);
        assert(overflows(e.x, e.y) == e.overflow);
        assert(status == e.overflow);
        assert(out == (e.overflow ? 17 : e.result));
    }
}

int main(void) {
    static const struct example addition[] = {
        { 4, -9, -5, 0 },
        { -1, -1, -2, 0 },
        { LLONG_MAX, 0, LLONG_MAX, 0 },
        { LLONG_MIN, 0, LLONG_MIN, 0 },
        { LLONG_MAX, 1, 0, 1 },
        { LLONG_MIN, -1, 0, 1 },
    };
    static const struct example subtraction[] = {
        { 4, -9, 13, 0 },
        { 0, 1, -1, 0 },
        { 0, LLONG_MIN, 0, 1 },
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
    check_examples(add_ovf, add_overflows, addition, sizeof addition / sizeof addition[0]);
    check_examples(sub_ovf, sub_overflows, subtraction, sizeof subtraction / sizeof subtraction[0]);
    check_examples(mul_ovf, mul_overflows, multiplication, sizeof multiplication / sizeof multiplication[0]);
    return 0;
}

#else /* CBMC harness: every operand pair, no fixture tables. */

long long nondet_long_long(void);
void __CPROVER_assert(_Bool assertion, const char *description);

int main(void) {
    {
        long long x = nondet_long_long();
        long long y = nondet_long_long();
        long long out = 17;
        int status = add_ovf(x, y, &out);
        if (add_overflows(x, y)) {
            __CPROVER_assert(status == 1, "addition overflow is reported");
            __CPROVER_assert(out == 17, "addition overflow leaves output untouched");
        } else {
            __CPROVER_assert(status == 0, "addition in range succeeds");
            __CPROVER_assert(out == x + y, "addition result is exact");
        }
    }
    {
        long long x = nondet_long_long();
        long long y = nondet_long_long();
        long long out = 17;
        int status = sub_ovf(x, y, &out);
        if (sub_overflows(x, y)) {
            __CPROVER_assert(status == 1, "subtraction overflow is reported");
            __CPROVER_assert(out == 17, "subtraction overflow leaves output untouched");
        } else {
            __CPROVER_assert(status == 0, "subtraction in range succeeds");
            __CPROVER_assert(out == x - y, "subtraction result is exact");
        }
    }
    {
        long long x = nondet_long_long();
        long long y = nondet_long_long();
        long long out = 17;
        int status = mul_ovf(x, y, &out);
        if (mul_overflows(x, y)) {
            __CPROVER_assert(status == 1, "multiplication overflow is reported");
            __CPROVER_assert(out == 17, "multiplication overflow leaves output untouched");
        } else {
            __CPROVER_assert(status == 0, "multiplication in range succeeds");
            __CPROVER_assert(out == x * y, "multiplication result is exact");
        }
    }
    return 0;
}

#endif
