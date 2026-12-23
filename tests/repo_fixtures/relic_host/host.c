/* A tiny protocol fixture, not an implementation of the Relic language. */
#include <stdio.h>
#include <string.h>

int main(int argc, char *argv[]) {
    char line[128];
    if (argc != 2) return 2;
    FILE *source = fopen(argv[1], "r");
    if (source == NULL) return 2;
    int matched = fgets(line, sizeof(line), source) != NULL
        && strcmp(line, "print(\"Relic fixture ok\")\n") == 0
        && fgetc(source) == EOF;
    fclose(source);
    if (!matched) return 1;
    puts("Relic fixture ok");
    return 0;
}
