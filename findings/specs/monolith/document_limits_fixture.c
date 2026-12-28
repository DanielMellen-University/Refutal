/* Synthetic standalone MONOLITH size-guard mirror. No app sources or I/O. */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define BYTE_LIMIT ((size_t)16777216)
#define LINE_LIMIT ((size_t)65536)

static bool chunk_fits(size_t prior, size_t incoming) {
    return prior <= BYTE_LIMIT && incoming <= BYTE_LIMIT - prior;
}

static bool final_line_fits(size_t separators) {
    return separators < LINE_LIMIT;
}

static bool save_fits(size_t lines, size_t first, size_t second) {
    if (lines > LINE_LIMIT) return false;
    size_t used = lines == 0 ? 0 : lines - 1;
    if (used > BYTE_LIMIT || first > BYTE_LIMIT - used) return false;
    used += first;
    return second <= BYTE_LIMIT - used;
}

int main(void) {
    assert(chunk_fits(0, 0));
    assert(chunk_fits(BYTE_LIMIT - 1, 1));
    assert(!chunk_fits(BYTE_LIMIT, 1));
    assert(!chunk_fits(SIZE_MAX, 1));
    assert(!chunk_fits(1, SIZE_MAX));

    assert(final_line_fits(LINE_LIMIT - 1));
    assert(!final_line_fits(LINE_LIMIT));

    assert(save_fits(0, 0, 0));
    assert(save_fits(2, BYTE_LIMIT - 2, 1));
    assert(!save_fits(2, BYTE_LIMIT - 1, 1));
    assert(save_fits(LINE_LIMIT, 0, 0));
    assert(!save_fits(LINE_LIMIT + 1, 0, 0));
    assert(!save_fits(1, SIZE_MAX, 0));
    return 0;
}
