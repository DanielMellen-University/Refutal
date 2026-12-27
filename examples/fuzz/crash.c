#include <stdio.h>
#include <stdlib.h>

/* Reads the input file named on the command line and aborts on "BUG!". */
int main(int argc, char **argv) {
    unsigned char buf[4096];
    size_t n, i;
    FILE *f;
    if (argc != 2) return 2;
    f = fopen(argv[1], "rb");
    if (!f) return 2;
    n = fread(buf, 1, sizeof buf, f);
    fclose(f);
    for (i = 0; i + 4 <= n; i++) {
        if (buf[i] == 'B' && buf[i + 1] == 'U' && buf[i + 2] == 'G' && buf[i + 3] == '!') abort();
    }
    return 0;
}
