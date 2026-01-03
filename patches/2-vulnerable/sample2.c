#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <errno.h>
#include <limits.h>

#define MAX_PATH 512

int extract_file(const char* archive_entry, const char* dest_dir) {
    char full_path[MAX_PATH];
    FILE *fp;
    size_t dest_len = strlen(dest_dir);
    size_t entry_len = strlen(archive_entry);
    
    if (dest_len == 0 || entry_len == 0) {
        fprintf(stderr, "Invalid empty path component\n");
        return -1;
    }
    
    if (dest_len + entry_len + 2 > MAX_PATH) {
        fprintf(stderr, "Path too long\n");
        return -1;
    }
    
    if (strstr(archive_entry, "..") != NULL || strchr(archive_entry, '/') != NULL) {
        fprintf(stderr, "Invalid path traversal attempt detected\n");
        return -1;
    }
    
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
    size_t dest_len = strlen(dest_dir);
    
    if (dest_len == 0) {
        fprintf(stderr, "Invalid empty destination directory\n");
        return -1;
    }
    
    if (dest_len >= MAX_PATH) {
        fprintf(stderr, "Destination path too long\n");
        return -1;
    }
    
    if (stat(dest_dir, &st) == -1) {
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
    
    if (count <= 0) {
        fprintf(stderr, "No files to extract\n");
        return 1;
    }

    return extract_archive(dest_dir, entries, count);
}
