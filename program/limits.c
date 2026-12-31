/* Ends the work on a document that takes too long or too much memory. See limits.blood.

   On Linux the watcher is a bare thread that a timer's signal starts, so that a document that is done in 0.05 seconds
   costs a few system calls: a usual thread took 0.3 ms of the 2 that a small Office file takes. Because the signal can
   come at any moment, and because the C library doesn't know of this thread, neither may use more of it than what is
   marked as safe in signals. The thread doesn't even call the kernel through it, as that would write to the `errno` of
   another one. On macOS and other processors a usual thread starts with the document. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <string.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach/mach.h>
#include <sys/sysctl.h>
#endif
#if defined __linux__ && (defined __x86_64__ || defined __aarch64__)
#define BARE 1
#include <sched.h>
#include <sys/syscall.h>
#include <sys/sysinfo.h>
#endif

/* In draw_guard.c. The second returns only if the program can't start again, and the third also where no files are read ahead. */
int bloodparse_may_start_over(void);
void bloodparse_start_over(const void *input, size_t length);
void bloodparse_start_alone(void);
uint64_t bloodparse_seconds_lost(void);

#define SECOND 1000000000ull
#define MEGABYTE 1048576ull
#define LOOK_EVERY (SECOND / 20)
/* A page can take a slow computer this long, and an OCR server may take it for each request. A made-up file with many pages gets it for each too, but only as it gets on. */
#define PAGE_SECONDS 60
/* what to do at a limit */
enum { END = 0, NEXT_FILE = 1, ANSWER = 2 };

/* Which documents there were, times 8, and how far this one is:
   GONE     no work, and no watcher
   ARMED    work, and the timer starts the watcher
   WORKING  work, and a watcher
   IDLE     no work. The watcher ends when it sees that, or goes on with the next document
   STOPPED  the document reached a limit */
enum { GONE, ARMED, WORKING, IDLE, STOPPED };
static uint64_t state;

static uint64_t most_seconds, most_megabytes; /* 0 is no limit */
static int pages_add; /* each page that takes long adds seconds */
static int is_share;  /* never more megabytes than three quarters of what the computer has */
/* Of this document: only written while there is no work. */
static int way;
static uint64_t begun_at, lost;
static const char *before, *next;
static size_t before_length, next_length;
static char texts[2][4400]; /* for a file of a batch: a name that doesn't fit can't be opened */
static uint64_t added; /* seconds */

static uint64_t phase_of(uint64_t s) { return s & 7; }
static uint64_t seen(void) { return __atomic_load_n(&state, __ATOMIC_ACQUIRE); }
static int change(uint64_t from, uint64_t to) {
    return __atomic_compare_exchange_n(&state, &from, (from & ~7ull) | to, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE);
}

static uint64_t now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t); /* without the kernel, and safe in signals */
    return (uint64_t)t.tv_sec * SECOND + (uint64_t)t.tv_nsec;
}

/* From here on what the watcher does. */

#ifdef BARE
/* What the kernel answers, without `errno`. */
static long ask(long number, long a, long b, long c, long d) {
#ifdef __x86_64__
    register long fourth __asm__("r10") = d;
    long answer;
    __asm__ volatile("syscall" : "=a"(answer) : "a"(number), "D"(a), "S"(b), "d"(c), "r"(fourth) : "rcx", "r11", "memory");
    return answer;
#else
    register long x8 __asm__("x8") = number;
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x3 __asm__("x3") = d;
    __asm__ volatile("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3) : "memory");
    return x0;
#endif
}
static long put(int fd, const char *from, size_t length) { return ask(SYS_write, fd, (long)from, (long)length, 0); }
static int is_interrupted(long answer) { return answer == -EINTR; }
static void rest(uint64_t ns) {
    struct timespec wait = {0, (long)ns};
    ask(SYS_nanosleep, (long)&wait, 0, 0, 0);
}
#else
static long put(int fd, const char *from, size_t length) { return (long)write(fd, from, length); }
static int is_interrupted(long answer) { return answer < 0 && errno == EINTR; }
static void rest(uint64_t ns) {
    struct timespec wait = {0, (long)ns};
    nanosleep(&wait, NULL);
}
#endif

#ifdef __APPLE__
static uint64_t computer_bytes(void) {
    uint64_t bytes = 0;
    size_t size = sizeof bytes;
    return sysctlbyname("hw.memsize", &bytes, &size, NULL, 0) == 0 ? bytes : 0;
}

/* What Activity Monitor shows: also what is compressed or swapped out, but no files that are only mapped. */
static uint64_t used_bytes(void) {
    task_vm_info_data_t info;
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count) != KERN_SUCCESS) return 0;
    return info.phys_footprint;
}
#elif defined BARE
/* The text of a small file. Empty if it can't be read. */
static void read_text(const char *path, char *to, size_t size) {
    size_t length = 0;
    long fd = ask(SYS_openat, AT_FDCWD, (long)path, O_RDONLY | O_CLOEXEC, 0), n;
    while (fd >= 0 && length + 1 < size && (n = ask(SYS_read, fd, (long)(to + length), (long)(size - 1 - length), 0)) > 0) length += (size_t)n;
    if (fd >= 0) ask(SYS_close, fd, 0, 0, 0);
    to[length] = 0;
}

/* The number after some spaces, 0 if there is none. */
static uint64_t number_at(const char *at) {
    uint64_t n = 0;
    while (*at == ' ' || *at == '\t') at++;
    while (*at >= '0' && *at <= '9' && n < UINT64_MAX / 100) n = n * 10 + (uint64_t)(*at++ - '0');
    return n;
}

/* The memory limit of the group that the line of /proc/self/cgroup from `mark` on names, 0 if there is none. */
static uint64_t group_bytes(const char *groups, const char *mark, const char *folder, const char *file) {
    char path[1024], text[64];
    const char *at = strstr(groups, mark);
    if (!at) return 0;
    at += strlen(mark);
    size_t start = strlen(folder), length = strcspn(at, "\n"), end = strlen(file) + 1;
    if (start + length + end > sizeof path) return 0;
    memcpy(path, folder, start);
    memcpy(path + start, at, length);
    memcpy(path + start + length, file, end);
    read_text(path, text, sizeof text);
    return number_at(text);
}

/* The computer's memory, or a container's if that is less. 0 if neither is known. */
static uint64_t computer_bytes(void) {
    static char groups[4096];
    char text[64];
    struct sysinfo info;
    uint64_t least = ask(SYS_sysinfo, (long)&info, 0, 0, 0) == 0 ? (uint64_t)info.totalram * info.mem_unit : 0, found[4];
    /* of the container, and of the program's own group, in both versions of Linux's groups */
    read_text("/sys/fs/cgroup/memory.max", text, sizeof text);
    found[0] = number_at(text);
    read_text("/sys/fs/cgroup/memory/memory.limit_in_bytes", text, sizeof text);
    found[1] = number_at(text);
    read_text("/proc/self/cgroup", groups, sizeof groups);
    found[2] = group_bytes(groups, "0::", "/sys/fs/cgroup", "/memory.max");
    found[3] = group_bytes(groups, ":memory:", "/sys/fs/cgroup/memory", "/memory.limit_in_bytes");
    for (int i = 0; i < 4; i++) if (found[i] > 0 && (least == 0 || found[i] < least)) least = found[i];
    return least;
}

/* Also what is swapped out, but no files that are only mapped: those cost nothing. */
static uint64_t used_bytes(void) {
    static char status[8192];
    static const char *const kinds[] = {"\nRssAnon:", "\nRssShmem:", "\nVmSwap:"};
    uint64_t kilobytes = 0;
    read_text("/proc/self/status", status, sizeof status);
    for (int i = 0; i < 3; i++) {
        const char *at = strstr(status, kinds[i]);
        if (at) kilobytes += number_at(at + strlen(kinds[i]));
    }
    return kilobytes * 1024;
}
#else
static uint64_t computer_bytes(void) { return 0; }
static uint64_t used_bytes(void) { return 0; }
#endif

static size_t add_text(char *to, size_t at, const char *text) {
    size_t length = strlen(text);
    memcpy(to + at, text, length);
    return at + length;
}

static size_t add_number(char *to, size_t at, uint64_t n) {
    char digits[20];
    size_t count = 0;
    do digits[count++] = (char)('0' + n % 10); while (n /= 10);
    while (count > 0) to[at++] = digits[--count];
    return at;
}

static void put_all(int fd, const char *from, size_t length) {
    while (length > 0) {
        long n = put(fd, from, length);
        if (is_interrupted(n)) continue;
        if (n <= 0) return;
        from += n;
        length -= (size_t)n;
    }
}

static void put_u64(char *to, uint64_t n) {
    for (int i = 7; i >= 0; i--, n >>= 8) to[i] = (char)(n & 255);
}

/* The document's work goes on meanwhile, but it can't finish any more: see `bloodparse_limits_end`. */
static void stop(int is_full, uint64_t most) {
    char text[512];
    size_t at = way == ANSWER ? add_text(text, 16, "{\"error\":\"") : 0;
    if (way == END) at = add_text(text, at, "Error: ");
    at = add_text(text, at, is_full ? "stopped, as the document needs more than " : "stopped, as the document takes longer than ");
    at = add_number(text, at, most);
    at = add_text(text, at, is_full ? " MB of memory (--max-memory or BLOODPARSE_MAX_MEMORY sets the limit)" : " s (--timeout or BLOODPARSE_TIMEOUT sets the limit)");
    at = add_text(text, at, way == ANSWER ? "\"}" : "\n");
    if (way == ANSWER) {
        put_u64(text, at - 16);
        put_u64(text + 8, 0);
    }
    /* If a page is being given up, the program starts again right now for the same document, and meets the limit then. */
    while (!bloodparse_may_start_over()) rest(LOOK_EVERY);
    /* Files that a batch reads at once share the memory, so it can't be told which needs too much. One after another shows it. The time is
       always that of the file whose turn it is, as it was the first of those that are left to be begun. */
    if (way == NEXT_FILE && is_full) bloodparse_start_alone();
    if (way == NEXT_FILE) put_all(STDERR_FILENO, before, before_length);
    put_all(way == ANSWER ? STDOUT_FILENO : STDERR_FILENO, text, at);
    if (way != END) bloodparse_start_over(next, next_length);
    _exit(1);
}

static void watch(void) {
    static uint64_t share; /* in megabytes, looked up once */
    static int knows_share;
    uint64_t document = 0, spent = 0, looked = 0; /* nanoseconds */
    for (;;) {
        uint64_t s = seen();
        if (phase_of(s) != WORKING) {
            if (phase_of(s) == IDLE && change(s, GONE)) return;
            continue;
        }
        if (s != document) {
            document = s;
            spent = lost * SECOND;
            looked = begun_at;
        }
        /* time in which the program was stopped, or the computer slept, doesn't count */
        uint64_t clock = now(), passed = clock - looked;
        looked = clock;
        spent += passed < SECOND ? passed : SECOND;
        if (is_share && !knows_share) share = computer_bytes() / 4 * 3 / MEGABYTE;
        knows_share = is_share;
        uint64_t seconds = most_seconds + __atomic_load_n(&added, __ATOMIC_RELAXED), megabytes = most_megabytes;
        if (is_share && share > 0 && share < megabytes) megabytes = share;
        int is_full = most_megabytes > 0 && used_bytes() / MEGABYTE >= megabytes;
        int is_late = most_seconds > 0 && spent / SECOND >= seconds;
        /* it fails if the document was done just now */
        if ((is_full || is_late) && change(s, STOPPED)) stop(is_full, is_full ? megabytes : seconds);
        rest(LOOK_EVERY);
    }
}

/* From here on what starts it. The document is WORKING by then. */

#ifdef BARE
static char stack[65536] __attribute__((aligned(16)));
static pid_t on_stack; /* the kernel sets this to 0 once the thread is gone */

static int watch_bare(void *unused) {
    (void)unused;
    watch();
    ask(SYS_exit, 0, 0, 0, 0);
    return 0;
}

/* All signals are blocked here, and so they are in the thread. */
static int start_thread(void) {
    int flags = CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM | CLONE_PARENT_SETTID | CLONE_CHILD_CLEARTID;
    /* the one before has seen that there was no work, and has a few instructions left */
    while (__atomic_load_n(&on_stack, __ATOMIC_ACQUIRE) != 0) sched_yield();
    return clone(watch_bare, stack + sizeof stack, flags, NULL, &on_stack, NULL, &on_stack) >= 0;
}

static void set_timer(uint64_t ns) {
    struct itimerval in = {{0, 0}, {0, (suseconds_t)(ns / 1000)}};
    setitimer(ITIMER_REAL, &in, NULL);
}

static void on_time(int number) {
    int saved = errno;
    uint64_t s = seen();
    (void)number;
    /* without a thread to spare there are no limits */
    if (phase_of(s) == ARMED && change(s, WORKING) && !start_thread()) change((s & ~7ull) | WORKING, GONE);
    errno = saved;
}
#else
static void *watch_usual(void *unused) {
    (void)unused;
    watch();
    return NULL;
}

static int start_thread(void) {
    pthread_t thread;
    if (pthread_create(&thread, NULL, watch_usual, NULL) != 0) return 0;
    pthread_detach(thread);
    return 1;
}
#endif

/* Starts the watcher now if the timer would do it. For draw_guard.c, which needs the timer: there is only one. */
void bloodparse_watch_now(void) {
    sigset_t all, mask;
    uint64_t s = seen();
    if (phase_of(s) != ARMED) return;
#ifdef BARE
    set_timer(0);
#endif
    /* signals are for the other threads */
    sigfillset(&all);
    pthread_sigmask(SIG_SETMASK, &all, &mask);
    if (change(s, WORKING) && !start_thread()) change((s & ~7ull) | WORKING, GONE);
    pthread_sigmask(SIG_SETMASK, &mask, NULL);
}

/* From here on what the program calls, always from the same thread. */

/* `grows` is whether each page that takes long adds to the seconds, and `shares` whether the megabytes are for a computer that has enough. */
void bloodparse_set_limits(uint64_t seconds, uint64_t megabytes, int grows, int shares) {
    most_seconds = seconds < 1000000000 ? seconds : 0;
    most_megabytes = megabytes < 1000000000 ? megabytes : 0;
    pages_add = grows;
    is_share = shares;
}

/* The work on a document begins. For NEXT_FILE `say` and `then` are copied, else the caller keeps them in place until it ends. */
void bloodparse_limits_begin(int what, const void *say, size_t say_length, const void *then, size_t then_length) {
    if (most_seconds == 0 && most_megabytes == 0) return;
    if (what == NEXT_FILE) {
        if (say_length > sizeof texts[0] || then_length > sizeof texts[1]) return;
        memcpy(texts[0], say, say_length);
        memcpy(texts[1], then, then_length);
        say = texts[0];
        then = texts[1];
    }
    way = what;
    before = say;
    before_length = say_length;
    next = then;
    next_length = then_length;
    begun_at = now();
    /* a new start after a crash (draw_guard.c) reads the same document again */
    lost = bloodparse_seconds_lost();
    __atomic_store_n(&added, 0, __ATOMIC_RELAXED);
    uint64_t s = seen(), number = (s & ~7ull) + 8;
    /* the watcher of the document before goes on with this one, if it hasn't ended */
    if (phase_of(s) == IDLE && __atomic_compare_exchange_n(&state, &s, number | WORKING, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) return;
    __atomic_store_n(&state, number | ARMED, __ATOMIC_RELEASE);
#ifdef BARE
    struct sigaction action;
    memset(&action, 0, sizeof action);
    action.sa_handler = on_time;
    action.sa_flags = SA_RESTART | SA_ONSTACK;
    sigfillset(&action.sa_mask);
    sigaction(SIGALRM, &action, NULL);
    set_timer(LOOK_EVERY);
#else
    bloodparse_watch_now();
#endif
}

/* The document is done. Doesn't come back if it was stopped just before, so that nothing is said or written twice. */
void bloodparse_limits_end(void) {
    for (;;) {
        uint64_t s = seen();
        if (phase_of(s) == STOPPED) {
            pause();
        } else if (phase_of(s) == ARMED) {
            if (!change(s, GONE)) continue;
#ifdef BARE
            set_timer(0);
#endif
            return;
        } else if (phase_of(s) != WORKING || change(s, IDLE)) {
            return;
        }
    }
}

/* So many pages will be read in a way that can take long. */
void bloodparse_limits_add_pages(uint64_t count) {
    if (pages_add && count < 1000000) __atomic_fetch_add(&added, count * PAGE_SECONDS, __ATOMIC_RELAXED);
}
