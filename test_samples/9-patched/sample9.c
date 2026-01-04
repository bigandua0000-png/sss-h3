#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <filename>\n", argv[0]);
        return 1;
    }

    char path[512];
    if (strlen(argv[1]) > 511 - 5) {
        fprintf(stderr, "Error: filename too long\n");
        return 1;
    }
    snprintf(path, sizeof(path), "data/%s", argv[1]);

    FILE *f = fopen(path, "rb");
    if (!f) {
        perror("fopen");
        return 1;
    }

    char buf[64];
    size_t n = fread(buf, 1, sizeof(buf) - 1, f);
    if (ferror(f)) {
        perror("fread");
        fclose(f);
        return 1;
    }
    buf[n] = '\0';
    fclose(f);

    puts(buf);
    return 0;
}
