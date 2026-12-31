/* What macOS knows of files and Blood doesn't tell. See mcp_folders.blood. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/stat.h>
#ifdef __APPLE__
#include <limits.h>
#include <sys/param.h>
#include <unistd.h>
#endif

/* Writes the path of a folder with the letters and accents that its names have on the disk, as macOS opens /users/ME/docs too.
   Gives its length, or 0 where the path stays as it is. */
uint64_t bloodparse_name_on_disk(const char *path, uint64_t length, char *out, uint64_t room) {
#ifdef __APPLE__
    char given[PATH_MAX], found[MAXPATHLEN];
    if (length >= sizeof given) return 0;
    memcpy(given, path, length);
    given[length] = 0;
    /* only to ask about it, so it needn't be readable */
    int folder = open(given, O_EVTONLY | O_DIRECTORY | O_CLOEXEC);
    if (folder < 0) return 0;
    int failed = fcntl(folder, F_GETPATH, found) < 0;
    close(folder);
    size_t size = failed ? 0 : strnlen(found, sizeof found);
    if (size == 0 || size > room) return 0;
    memcpy(out, found, size);
    return size;
#else
    (void)path, (void)length, (void)out, (void)room;
    return 0;
#endif
}

/* 1 for a file or folder that the Finder hides because of its flag, as ~/Library. */
int32_t bloodparse_has_hidden_flag(const char *path, uint64_t length) {
#ifdef __APPLE__
    char given[PATH_MAX];
    struct stat info;
    if (length >= sizeof given) return 0;
    memcpy(given, path, length);
    given[length] = 0;
    return lstat(given, &info) == 0 && (info.st_flags & UF_HIDDEN) != 0;
#else
    (void)path, (void)length;
    return 0;
#endif
}
