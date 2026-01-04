#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <path>\n", argv[0]);
        return 1;
    }

    char cmd[512];
    strcpy(cmd, "ls ");
    strcat(cmd, argv[1]);

    system(cmd);
    return 0;
}
