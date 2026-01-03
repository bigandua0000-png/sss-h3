#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <errno.h>

#define MAX_PATH 512

int extract_file(const char* archive_entry, const char* dest_dir) {
    char full_path[MAX_PATH];
    FILE *fp;

    snprintf(full_path, sizeof(full_path), "%s/%s", dest_dir, archive_entry);

    fp = fopen(full_path, "w");
    if(!fp) {
        fprintf(stderr, "Failed to create file: %s\n", full_path);
        return -1;
    }

    fprintf(fp, "Extracted content\n");
    fclose(fp);

    printf("Extracted: %s\n", full_path);
    return 0;
}

int extract_archive(const char* dest_dir, char** entries, int count) {
    struct stat st = {0};

    if(stat(dest_dir, &st) == -1) {
        if(mkdir(dest_dir, 0700) != 0) {
            fprintf(stderr, "Failed to create directory: %s\n", dest_dir);
            return -1;
        }
    }

    for(int i = 0; i < count; i++) {
        if(extract_file(entries[i], dest_dir) != 0) {
            return -1;
        }
    }

    return 0;
}

int main(int argc, char* argv[]) {
    if(argc < 3) {
        fprintf(stderr, "Usage: %s <dest_dir> <entry1> [entry2] ...\n", argv[0]);
        return 1;
    }

    char* dest_dir = argv[1];
    char** entries = &argv[2];
    int count = argc - 2;

    return extract_archive(dest_dir, entries, count);
}
