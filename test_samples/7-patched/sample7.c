#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <path>\n", argv[0]);
        return 1;
    }

    char cmd[512];
    int ret = snprintf(cmd, sizeof(cmd), "ls %s", argv[1]);
    if (ret < 0 || ret >= (int)sizeof(cmd)) {
        fprintf(stderr, "Error: Path too long\n");
        return 1;
    }

    system(cmd);
    return 0;
}
