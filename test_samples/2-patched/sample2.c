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
    
    if (archive_entry == NULL || dest_dir == NULL) {
        fprintf(stderr, "Error: NULL parameter passed to extract_file\n");
        return -1;
    }
    
    if (strlen(archive_entry) == 0 || strlen(dest_dir) == 0) {
        fprintf(stderr, "Error: Empty string parameter passed to extract_file\n");
        return -1;
    }
    
    size_t dest_len = strlen(dest_dir);
    size_t entry_len = strlen(archive_entry);
    
    if (dest_len >= MAX_PATH || entry_len >= MAX_PATH) {
        fprintf(stderr, "Error: Path component too long\n");
        return -1;
    }
    
    if (dest_len + entry_len + 2 > MAX_PATH) {
        fprintf(stderr, "Error: Combined path too long\n");
        return -1;
    }
    
    int written = snprintf(full_path, sizeof(full_path), "%s/%s", dest_dir, archive_entry);
    if (written < 0 || (size_t)written >= sizeof(full_path)) {
        fprintf(stderr, "Error: Path construction failed\n");
        return -1;
    }
    
    if (strstr(archive_entry, "..") != NULL) {
        fprintf(stderr, "Error: Path traversal attempt detected: %s\n", archive_entry);
        return -1;
    }
    
    if (strchr(archive_entry, '/') != NULL || strchr(archive_entry, '\\') != NULL) {
        fprintf(stderr, "Error: Entry contains path separators: %s\n", archive_entry);
        return -1;
    }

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
    
    if (dest_dir == NULL || entries == NULL) {
        fprintf(stderr, "Error: NULL parameter passed to extract_archive\n");
        return -1;
    }
    
    if (strlen(dest_dir) == 0) {
        fprintf(stderr, "Error: Empty destination directory\n");
        return -1;
    }
    
    if (count < 0) {
        fprintf(stderr, "Error: Invalid entry count\n");
        return -1;
    }
    
    if (strstr(dest_dir, "..") != NULL) {
        fprintf(stderr, "Error: Path traversal attempt detected in destination directory\n");
        return -1;
    }

    if(stat(dest_dir, &st) == -1) {
        if(mkdir(dest_dir, 0700) != 0) {
            fprintf(stderr, "Failed to create directory: %s\n", dest_dir);
            return -1;
        }
    } else {
        if (!S_ISDIR(st.st_mode)) {
            fprintf(stderr, "Error: Destination exists but is not a directory: %s\n", dest_dir);
            return -1;
        }
    }

    for(int i = 0; i < count; i++) {
        if (entries[i] == NULL) {
            fprintf(stderr, "Error: NULL entry at index %d\n", i);
            return -1;
        }
        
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
