#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <count>\n", argv[0]);
        return 1;
    }

    uint32_t count = (uint32_t)strtoul(argv[1], NULL, 10);
    size_t bytes = count * sizeof(int);

    int *arr = (int *)malloc(bytes);
    if (!arr) {
        return 1;
    }

    for (uint32_t i = 0; i < count; i++) {
        arr[i] = (int)i;
    }

    printf("arr[0]=%d\n", arr[0]);
    free(arr);
    return 0;
}
