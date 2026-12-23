/* Synthetic model: the value three disproves a stricter invariant. */
unsigned int nondet_uint(void);
void __CPROVER_assume(_Bool assumption);
void __CPROVER_input(const char *id, ...);
void __CPROVER_assert(_Bool assertion, const char *description);

int main(void) {
    unsigned int sample = nondet_uint();
    __CPROVER_assume(sample <= 3u);
    __CPROVER_input("sample", sample);
    __CPROVER_assert(sample < 3u, "sample is strictly below three");
    return 0;
}
