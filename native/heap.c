/* A setting of the heap that Blood can't reach. */
#ifdef __linux__
#include <malloc.h>
#endif

/* Blood's runtime has glibc keep blocks of up to 32 MB in each thread's share of the heap, which is fast but never gives all of
 * their room back. With this, blocks from 256 KB on go back to the system as they are freed. Other systems have no such
 * setting, and get nothing. */
int bloodparse_returns_large_blocks = 0; /* program/large_blocks.c asks, whose limit is higher */
void bloodparse_return_large_blocks(void) {
#ifdef __GLIBC__
    bloodparse_returns_large_blocks = 1;
    mallopt(M_MMAP_THRESHOLD, 262144);
    mallopt(M_TRIM_THRESHOLD, 262144);
#endif
}
