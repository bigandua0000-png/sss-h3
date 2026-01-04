#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <limits.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <count>\n", argv[0]);
        return 1;
    }

    char *endptr;
    unsigned long val = strtoul(argv[1], &endptr, 10);
    if (*endptr != '\0' || argv[1][0] == '\0' || val == ULONG_MAX) {
        fprintf(stderr, "Invalid count value\n");
        return 1;
    }

    if (val > SIZE_MAX / sizeof(int)) {
        fprintf(stderr, "Count too large\n");
        return 1;
    }

    uint32_t count = (uint32_t)val;
    if (count != val) {
        fprintf(stderr, "Count out of range\n");
        return 1;
    }

    size_t bytes = count * sizeof(int);

    int *arr = (int *)malloc(bytes);
    if (!arr && bytes > 0) {
        return 1;
    }

    for (uint32_t i = 0; i < count; i++) {
        arr[i] = (int)i;
    }

    if (count > 0) {
        printf("arr[0]=%d\n", arr[0]);
    }
    free(arr);
    return 0;
}
