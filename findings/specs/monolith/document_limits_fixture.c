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

static bool edit_fits(size_t bytes, size_t lines,
                      size_t removed_bytes, size_t removed_breaks,
                      size_t inserted_bytes, size_t inserted_breaks) {
    if (removed_bytes > bytes) return false;
    if (lines == 0) lines = 1;
    if (removed_breaks > lines - 1) return false;
    size_t kept_lines = lines - removed_breaks;
    if (kept_lines > LINE_LIMIT || inserted_breaks > LINE_LIMIT - kept_lines)
        return false;
    size_t kept_bytes = bytes - removed_bytes;
    return kept_bytes <= BYTE_LIMIT && inserted_bytes <= BYTE_LIMIT - kept_bytes;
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

    assert(edit_fits(BYTE_LIMIT, LINE_LIMIT, 1, 1, 1, 1));
    assert(!edit_fits(BYTE_LIMIT, LINE_LIMIT, 1, 1, 2, 1));
    assert(!edit_fits(BYTE_LIMIT, LINE_LIMIT, 1, 1, 1, 2));
    assert(edit_fits(0, 0, 0, 0, 1, 0));
    assert(!edit_fits(0, 0, 1, 0, 0, 0));
    assert(!edit_fits(0, 1, 0, 1, 0, 0));
    assert(!edit_fits(0, 1, 0, 0, SIZE_MAX, 0));
    assert(!edit_fits(0, 1, 0, 0, 0, SIZE_MAX));
    assert(!edit_fits(SIZE_MAX, 1, 0, 0, 0, 0));
    assert(!edit_fits(0, SIZE_MAX, 0, 0, 0, 0));
    return 0;
}
