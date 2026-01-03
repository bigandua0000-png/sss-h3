#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>

static uint64_t
atol10(const char *p, size_t char_cnt)
{
    uint64_t l;
    int digit;

    if (char_cnt == 0)
        return (0);

    l = 0;
    digit = *p - '0';
    while (digit >= 0 && digit < 10 && char_cnt-- > 0) {
        l = (l * 10) + digit;
        digit = *++p - '0';
    }
    return (l);
}

static int64_t
atol8(const char *p, size_t char_cnt)
{
    int64_t l;
    int digit;

    if (char_cnt == 0)
        return (0);

    l = 0;
    while (char_cnt-- > 0) {
        if (*p >= '0' && *p <= '7') {
            digit = *p - '0';
            p++;
            l <<= 3;
            l |= digit;
        } else
            return (l);
    }
    return (l);
}

int main(int argc, char* argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <decimal|octal> <number_string>\n", argv[0]);
        return 1;
    }

    size_t len = strlen(argv[2]);

    if (strcmp(argv[1], "decimal") == 0) {
        uint64_t result = atol10(argv[2], len);
        printf("Decimal result: %llu\n", (unsigned long long)result);
    } else if (strcmp(argv[1], "octal") == 0) {
        int64_t result = atol8(argv[2], len);
        printf("Octal result: %lld\n", (long long)result);
    } else {
        fprintf(stderr, "Invalid mode. Use 'decimal' or 'octal'\n");
        return 1;
    }

    return 0;
}
