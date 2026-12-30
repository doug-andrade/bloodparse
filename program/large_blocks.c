/* Keeps little of the memory that was let go of. */
#ifdef __linux__
#include <malloc.h>
#endif

/* The GNU C library takes large blocks from the system one by one and gives them back at once, but it calls more and more
   sizes small, up to 32 MB, each time a program lets one go. Pictures of pages then stay in holes between other memory,
   for each thread anew. This keeps the limit at 4 MB: with a lower one the system has more to do. With an OCR server it is
   lower already (native/heap.c), and stays so. */
extern int bloodparse_returns_large_blocks;
void bloodparse_give_back_large_blocks(void) {
#ifdef __GLIBC__
    if (bloodparse_returns_large_blocks) return;
    mallopt(M_MMAP_THRESHOLD, 4 * 1024 * 1024);
    mallopt(M_TRIM_THRESHOLD, 4 * 1024 * 1024);
#endif
}
