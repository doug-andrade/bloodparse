/* Keeps memory low where several files are read at once. See batch_ahead.blood. */
#include <stdint.h>
#ifdef __linux__
#include <malloc.h>
#endif

/* The GNU C library keeps memory that was let go of, for each thread by itself, and keeps larger blocks the more of them a
   program has let go of. After some hundred files that is more than all else. So large blocks go back to the system at
   once from here on, and the threads share three stores. */
void bloodparse_keep_little_memory(void) {
#ifdef __GLIBC__
    mallopt(M_MMAP_THRESHOLD, 128 * 1024);
    mallopt(M_TRIM_THRESHOLD, 256 * 1024);
    mallopt(M_ARENA_MAX, 3);
#endif
}

/* How many bytes the program uses of the memory that the C library gave it, 0 if that can't be told. */
uint64_t bloodparse_memory_in_use(void) {
#ifdef __GLIBC__
#if __GLIBC_PREREQ(2, 33)
    struct mallinfo2 now = mallinfo2();
    return (uint64_t)now.uordblks + now.hblkhd;
#else
    struct mallinfo now = mallinfo();
    return (uint64_t)(unsigned)now.uordblks + (unsigned)now.hblkhd;
#endif
#else
    return 0;
#endif
}
