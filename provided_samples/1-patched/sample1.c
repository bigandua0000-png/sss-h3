#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int extractVersionQuadFromString(const char* string, int* quad) {
    const char* nextNumber = string;
    for (int i = 0; i < 4; i++) {
        quad[i] = (int)strtol(nextNumber, (char**)&nextNumber, 10);

        if (*nextNumber != 0) {
            nextNumber++;
        }
    }

    return 0;
}

int main(int argc, char* argv[]) {
    int quad[4];

    if (argc != 2) {
        fprintf(stderr, "Usage: %s <version_string>\n", argv[0]);
        return 1;
    }

    if (extractVersionQuadFromString(argv[1], quad) == 0) {
        printf("Version: %d.%d.%d.%d\n", quad[0], quad[1], quad[2], quad[3]);
        return 0;
    }

    fprintf(stderr, "Invalid version string\n");
    return 1;
}
