#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <limits.h>
#include <errno.h>

static int
atol10_safe(const char *p, size_t char_cnt, uint64_t *result)
{
    uint64_t l = 0;
    int digit;
    
    if (p == NULL || result == NULL) {
        return -1;
    }

    while (char_cnt-- > 0 && *p != '\0') {
        if (*p < '0' || *p > '9') {
            return -1;
        }
        digit = *p - '0';
        
        if (l > (UINT64_MAX / 10)) {
            return -1;
        }
        l = l * 10;
        
        if (l > UINT64_MAX - digit) {
            return -1;
        }
        l = l + digit;
        
        p++;
    }
    *result = l;
    return 0;
}

static int
atol8_safe(const char *p, size_t char_cnt, int64_t *result)
{
    int64_t l = 0;
    int digit;
    
    if (p == NULL || result == NULL) {
        return -1;
    }

    while (char_cnt-- > 0 && *p != '\0') {
        if (*p < '0' || *p > '7') {
            return -1;
        }
        digit = *p - '0';
        
        if (l > (INT64_MAX >> 3)) {
            return -1;
        }
        l = l << 3;
        
        if (l > INT64_MAX - digit) {
            return -1;
        }
        l = l | digit;
        
        p++;
    }
    *result = l;
    return 0;
}

int main(int argc, char* argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <decimal|octal> <number_string>\n", argv[0]);
        return 1;
    }

    size_t len = strlen(argv[2]);

    if (strcmp(argv[1], "decimal") == 0) {
        uint64_t result;
        if (atol10_safe(argv[2], len, &result) != 0) {
            fprintf(stderr, "Invalid decimal number or overflow\n");
            return 1;
        }
        printf("Decimal result: %llu\n", (unsigned long long)result);
    } else if (strcmp(argv[1], "octal") == 0) {
        int64_t result;
        if (atol8_safe(argv[2], len, &result) != 0) {
            fprintf(stderr, "Invalid octal number or overflow\n");
            return 1;
        }
        printf("Octal result: %lld\n", (long long)result);
    } else {
        fprintf(stderr, "Invalid mode. Use 'decimal' or 'octal'\n");
        return 1;
    }

    return 0;
}
