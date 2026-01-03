#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <limits.h>
#include <errno.h>

static uint64_t
atol10(const char *p, size_t char_cnt)
{
    uint64_t l = 0;
    int digit;

    while (char_cnt-- > 0) {
        if (*p < '0' || *p > '9') {
            break;
        }
        
        digit = *p - '0';
        
        // Check for overflow
        if (l > (UINT64_MAX - digit) / 10) {
            errno = ERANGE;
            return UINT64_MAX;
        }
        
        l = (l * 10) + digit;
        p++;
    }
    return l;
}

static int64_t
atol8(const char *p, size_t char_cnt)
{
    int64_t l = 0;
    int digit;

    while (char_cnt-- > 0) {
        if (*p < '0' || *p > '7') {
            break;
        }
        
        digit = *p - '0';
        
        // Check for overflow
        if (l > (INT64_MAX >> 3) || (l == (INT64_MAX >> 3) && digit > (INT64_MAX & 7))) {
            errno = ERANGE;
            return INT64_MAX;
        }
        
        l = (l << 3) | digit;
        p++;
    }
    return l;
}

int main(int argc, char* argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <decimal|octal> <number_string>\n", argv[0]);
        return 1;
    }

    size_t len = strlen(argv[2]);

    if (strcmp(argv[1], "decimal") == 0) {
        errno = 0;
        uint64_t result = atol10(argv[2], len);
        if (errno == ERANGE) {
            fprintf(stderr, "Error: Decimal value out of range\n");
            return 1;
        }
        printf("Decimal result: %llu\n", (unsigned long long)result);
    } else if (strcmp(argv[1], "octal") == 0) {
        errno = 0;
        int64_t result = atol8(argv[2], len);
        if (errno == ERANGE) {
            fprintf(stderr, "Error: Octal value out of range\n");
            return 1;
        }
        printf("Octal result: %lld\n", (long long)result);
    } else {
        fprintf(stderr, "Invalid mode. Use 'decimal' or 'octal'\n");
        return 1;
    }

    return 0;
}
