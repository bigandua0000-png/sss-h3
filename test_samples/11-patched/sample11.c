#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char *p = (char *)malloc(8);
    if (!p) {
        return 1;
    }

    strcpy(p, "HELLO");
    
    puts(p);
    
    free(p);
    p = NULL;
    
    return 0;
}
