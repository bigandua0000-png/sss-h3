#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int extractVersionQuadFromString(const char* string, int* quad) {
    char versionString[128];
    char* nextDot;
    char* nextNumber;
    int i;

    if (strlen(string) >= sizeof(versionString)) {
        return -1;
    }

    strncpy(versionString, string, sizeof(versionString) - 1);
    versionString[sizeof(versionString) - 1] = '\0';
    
    nextNumber = versionString;

    for (i = 0; i < 4; i++) {
        if (i == 3) {
            nextDot = strchr(nextNumber, '\0');
        }
        else {
            nextDot = strchr(nextNumber, '.');
        }
        if (nextDot == NULL) {
            return -1;
        }

        *nextDot = '\0';
        quad[i] = atoi(nextNumber);
        nextNumber = nextDot + 1;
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
