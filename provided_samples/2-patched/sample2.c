#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <errno.h>
#include <limits.h>
#include <unistd.h>

#define MAX_PATH 512

char* normalize_path(const char* path) {
    char* resolved = realpath(path, NULL);
    return resolved;
}

int is_safe_path(const char* base_dir, const char* target_path) {
    char* resolved_base = normalize_path(base_dir);
    char* resolved_target = normalize_path(target_path);

    if(!resolved_base || !resolved_target) {
        if(resolved_base) free(resolved_base);
        if(resolved_target) free(resolved_target);
        return 0;
    }

    size_t base_len = strlen(resolved_base);
    int is_safe = (strncmp(resolved_base, resolved_target, base_len) == 0);

    free(resolved_base);
    free(resolved_target);

    return is_safe;
}

int extract_file(const char* archive_entry, const char* dest_dir) {
    char full_path[MAX_PATH];
    FILE *fp;

    if(strstr(archive_entry, "..") != NULL) {
        fprintf(stderr, "Invalid path: %s\n", archive_entry);
        return -1;
    }

    snprintf(full_path, sizeof(full_path), "%s/%s", dest_dir, archive_entry);

    char temp_file[MAX_PATH];
    snprintf(temp_file, sizeof(temp_file), "%s.tmp", full_path);

    fp = fopen(temp_file, "w");
    if(!fp) {
        fprintf(stderr, "Failed to create file: %s\n", temp_file);
        return -1;
    }

    fprintf(fp, "Extracted content\n");
    fclose(fp);

    if(!is_safe_path(dest_dir, temp_file)) {
        fprintf(stderr, "Path traversal detected: %s\n", archive_entry);
        unlink(temp_file);
        return -1;
    }

    rename(temp_file, full_path);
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
