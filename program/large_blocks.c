/* Keeps little of the memory that was let go of. */
#ifdef __linux__
#include <malloc.h>
#include <stdlib.h>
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

/* PDFium has a heap of its own, mimalloc, which gives back what was let go of only after a second or more. By then many more
   pages were read or drawn, so the faster the rest is, the more is held at once. Here it gives it back immediately. mimalloc looks for
   this variable when PDFium is loaded, which is at the first call of one of its functions, so after this. One that is set stays. */
#ifdef __linux__
__attribute__((constructor)) static void give_back_what_pdfium_let_go_of(void) { setenv("MIMALLOC_PURGE_DELAY", "0", 0); }
#endif
