/* Starts this program again, without drawing a page that crashed it or took too long, or without reading files ahead if it
   crashed while it did. See draw_guard.blood. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#else
#include <sys/prctl.h>
#endif

/* The pages that were given up, as "12c0/3,7t60/75,": page 12 crashed in less than a second and page 7 took too long, 60
   seconds, and 3 and 75 seconds after the document was begun. "7r0/0," at the end stands for all pages after page 7. */
#define LIST "BLOODPARSE_UNDRAWN="
/* "5/1234": what was read from stdin is behind file descriptor 5, 1234 bytes. */
#define REST "BLOODPARSE_RESUME="
/* A batch crashed while it read files ahead, and reads one after another from there on. */
#define ALONE "BLOODPARSE_ONE_BY_ONE=1"
#define MOST_PAGES 16
#define MOST_PARTS 16
#define PAGE_SECONDS 60

extern char **environ;

/* In limits.c. */
void bloodparse_watch_now(void);

static const int crashes[] = {SIGSEGV, SIGBUS, SIGILL, SIGTRAP, SIGFPE, SIGABRT};
#define CRASHES (sizeof crashes / sizeof *crashes)

static char **arguments, **variables;
static char program[4096], list[sizeof LIST + 64 * (MOST_PAGES + 1)], rest[sizeof REST + 48], shared_name[32];
static struct stat own_file;
static size_t listed; /* bytes of `list` in use */
static struct { uint64_t page; int why; } undrawn[MOST_PAGES + 1];
static int undrawn_count;
/* What the pages that were given up took by themselves, and with all that was read again because of them. */
static uint64_t page_seconds, all_seconds, limit = PAGE_SECONDS;
static struct { const void *at; size_t length; } parts[MOST_PARTS];
static int part_count, resumed = -1;
static uint64_t resumed_length;
static volatile sig_atomic_t is_drawing;
static int is_restarting, is_starting_over, is_ahead;
static uint64_t page, drawn_from, begun;
static pthread_t drawer;
static pthread_t settler; /* the thread that writes what a batch gives */
static int is_settling;   /* it is writing the result of a file that is read, and then calls `bloodparse_reach_place` */
static struct sigaction before[CRASHES], before_ahead[CRASHES];
/* Where a batch is, in place of `parts`: the one of the two texts that counts, -1 without a batch and -2 if it can't be told. */
static char places[2][4200];
static size_t place_lengths[2];
static int placed = -1, next_placed = -1, is_alone, is_past; /* `is_past` if `parts` says where to go on after all */
static size_t variable_count;
static sigset_t first_mask;

/* The C library passes these to every constructor, on Linux with glibc and on macOS. */
__attribute__((constructor)) static void keep_arguments(int count, char **given, char **environment) {
    (void)count;
    (void)environment;
    arguments = given;
    pthread_sigmask(SIG_SETMASK, NULL, &first_mask);
}

static uint64_t seconds_of(clockid_t clock) {
    struct timespec now;
    return clock_gettime(clock, &now) == 0 ? (uint64_t)now.tv_sec : 0;
}

static void read_list(void) {
    const char *at = getenv("BLOODPARSE_UNDRAWN");
    memcpy(list, LIST, sizeof LIST);
    listed = sizeof LIST - 1;
    while (at && *at && undrawn_count <= MOST_PAGES) {
        unsigned long long number, own, all;
        char why;
        int length = 0;
        if (sscanf(at, "%20llu%c%20llu/%20llu,%n", &number, &why, &own, &all, &length) != 4 || length == 0 || length > 64) return;
        memcpy(list + listed, at, (size_t)length);
        listed += (size_t)length;
        undrawn[undrawn_count].page = number;
        undrawn[undrawn_count++].why = why == 't' ? 2 : why == 'r' ? 3 : 1;
        page_seconds += own;
        all_seconds += all;
        at += length;
    }
}

/* From here on only what a signal handler may do. */

static size_t put_number(char *to, uint64_t n) {
    char digits[20];
    size_t count = 0;
    do digits[count++] = (char)('0' + n % 10); while (n /= 10);
    for (size_t i = 0; i < count; i++) to[i] = digits[count - 1 - i];
    return count;
}

static size_t put_page(char *to, uint64_t number, char why, uint64_t own, uint64_t all) {
    size_t at = put_number(to, number);
    to[at++] = why;
    at += put_number(to + at, own);
    to[at++] = '/';
    at += put_number(to + at, all);
    to[at++] = ',';
    to[at] = 0;
    return at;
}

/* Puts what was read from stdin where the new program finds it. It is only in memory, as it can hold a password. */
static int keep_rest(void) {
    size_t length = 0;
    int now = is_past ? -1 : __atomic_load_n(&placed, __ATOMIC_ACQUIRE);
    if (now == -2) return 0;
    if (now >= 0) {
        parts[0].at = places[now];
        parts[0].length = place_lengths[now];
        part_count = 1;
    }
    for (int i = 0; i < part_count; i++) length += parts[i].length;
    if (length == 0) return 1;
#ifdef __APPLE__
    int fd = shm_open(shared_name, O_RDWR | O_CREAT | O_EXCL, 0600);
    if (fd >= 0) shm_unlink(shared_name);
    if (fd >= 0) fcntl(fd, F_SETFD, 0); /* stays open in the new program */
#else
    int fd = memfd_create("bloodparse", 0);
#endif
    if (fd < 0) return 0;
    char *to = ftruncate(fd, (off_t)length) == 0 ? mmap(NULL, length, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0) : MAP_FAILED;
    if (to == MAP_FAILED) {
        close(fd);
        return 0;
    }
    size_t at = 0;
    for (int i = 0; i < part_count; i++) {
        if (parts[i].length > 0) memcpy(to + at, parts[i].at, parts[i].length);
        at += parts[i].length;
    }
    munmap(to, length);
    at = sizeof REST - 1;
    at += put_number(rest + at, (uint64_t)fd);
    rest[at++] = '/';
    at += put_number(rest + at, length);
    rest[at] = 0;
    return 1;
}

/* Where the program goes by its path (macOS), another one may be there by now. */
static int is_same_program(void) {
    struct stat now;
    return stat(program, &now) == 0 && now.st_dev == own_file.st_dev && now.st_ino == own_file.st_ino && now.st_mtime == own_file.st_mtime;
}

/* Only one thread may start the program again. */
static int may_restart(void) {
    if (__atomic_exchange_n(&is_restarting, 1, __ATOMIC_ACQ_REL) == 0) return 1;
    /* another one is about to, with another document */
    while (__atomic_load_n(&is_starting_over, __ATOMIC_ACQUIRE)) pause();
    return 0;
}

/* Returns only if it can't be done. */
static void replace_program(void) {
    struct itimerval none = {{0, 0}, {0, 0}};
    setitimer(ITIMER_REAL, &none, NULL);
    /* what is blocked and what is ignored stays so in the new program, but handlers don't */
    pthread_sigmask(SIG_SETMASK, &first_mask, NULL);
    execve(program, arguments, variables);
}

/* Starts the program again with `list` as it is. Returns only if it can't be done. */
static void run_again(void) {
    if (!is_same_program()) return;
    if (!keep_rest()) return;
    replace_program();
}

/* Returns only if it can't be done. `drawn` is how many seconds of work went into the page. */
static void start_again(char why, uint64_t drawn) {
    if (undrawn_count >= MOST_PAGES) return;
    uint64_t lost = seconds_of(CLOCK_MONOTONIC) - begun;
    size_t at = listed;
    at += put_page(list + at, page, why, drawn, lost);
    /* No file may take long in this way: the pages themselves twice the limit of one, and from the third on that is also the
       limit for all that is read again. The pages before this one keep their OCR, as they are known to work. */
    if (undrawn_count + 1 == MOST_PAGES || page_seconds + drawn >= 2 * limit || (undrawn_count >= 2 && all_seconds + lost >= 2 * limit)) {
        put_page(list + at, page, 'r', 0, 0);
    }
    run_again();
}

#define MOST_WAITS 250 /* 5 seconds */

static void wait_a_little(void) {
    struct timespec some = {0, 20000000};
    nanosleep(&some, NULL);
}

/* A crash while files are read ahead, in any thread. The new program goes on at the first file that isn't written yet, and reads one
   after another. So a file that crashes it again does so in its turn, when all before it are written. */
static void on_crash_ahead(int number) {
    int saved = errno;
    while (__atomic_exchange_n(&is_restarting, 1, __ATOMIC_SEQ_CST)) wait_a_little();
    /* A file that is being written is ended first, or what is said about it would be said again. Both flags are changed before the other
       is looked at, in one order for all threads, so either this waits or the other thread does. It may never end, as it can need a lock
       that the crashed thread has. */
    if (!pthread_equal(pthread_self(), settler)) {
        for (int i = 0; i < MOST_WAITS && __atomic_load_n(&is_settling, __ATOMIC_SEQ_CST); i++) wait_a_little();
    }
    list[listed] = 0;
    variables[variable_count] = ALONE;
    run_again();
    for (size_t i = 0; i < CRASHES; i++) sigaction(crashes[i], &before_ahead[i], NULL);
    if (number == SIGABRT || number == SIGTRAP) raise(number);
    errno = saved;
}

static void on_crash(int number) {
    int saved = errno;
    if (is_drawing && pthread_equal(pthread_self(), drawer) && may_restart()) {
        start_again('c', seconds_of(CLOCK_THREAD_CPUTIME_ID) - drawn_from);
    }
    /* as if this weren't here: what was there before gets the signal when the instruction runs again, or now */
    for (size_t i = 0; i < CRASHES; i++) sigaction(crashes[i], &before[i], NULL);
    if (number == SIGABRT || number == SIGTRAP) raise(number);
    errno = saved;
}

static void on_alarm(int number) {
    int saved = errno;
    if (!pthread_equal(pthread_self(), drawer)) {
        /* so that the page can't end meanwhile */
        if (is_drawing) pthread_kill(drawer, number);
    } else if (is_drawing) {
        /* The time that this thread worked: the program may have been stopped, or the computer busy. */
        uint64_t drawn = seconds_of(CLOCK_THREAD_CPUTIME_ID) - drawn_from;
        if (drawn >= limit) {
            /* unless another thread crashed and does it */
            if (may_restart()) {
                start_again('t', drawn);
                __atomic_store_n(&is_restarting, 0, __ATOMIC_RELEASE);
            }
        } else {
            struct itimerval more = {{0, 0}, {(time_t)(limit - drawn), 0}};
            setitimer(ITIMER_REAL, &more, NULL);
        }
    }
    errno = saved;
}

/* From here on what the program calls. */

/* Keeps where a batch will be, without that counting yet. */
void bloodparse_next_place(const void *at, size_t length) {
    int next = placed == 0;
    /* no file has so long a name, as none could be opened by it */
    if (length > sizeof places[0]) next = -2;
    else {
        memcpy(places[next], at, length);
        place_lengths[next] = length;
    }
    next_placed = next;
}

/* From here on the batch is there, for a new start. This takes no lock and no memory: a crashed thread may hold the lock of the C library's
   memory. So after a file is told about only this may follow, or the file is told about again. */
void bloodparse_reach_place(void) {
    begun = seconds_of(CLOCK_MONOTONIC);
    __atomic_store_n(&placed, next_placed, __ATOMIC_RELEASE);
    __atomic_store_n(&is_settling, 0, __ATOMIC_SEQ_CST);
    while (__atomic_load_n(&is_restarting, __ATOMIC_SEQ_CST)) wait_a_little();
}

/* A file of the batch is read. From here to `bloodparse_reach_place` its result is written and told about, which a crash in another
   thread doesn't interrupt. */
void bloodparse_settles(void) {
    if (!is_ahead) return;
    __atomic_store_n(&is_settling, 1, __ATOMIC_SEQ_CST);
    if (!__atomic_load_n(&is_restarting, __ATOMIC_SEQ_CST)) return;
    __atomic_store_n(&is_settling, 0, __ATOMIC_SEQ_CST);
    /* the new program reads the file again */
    for (;;) wait_a_little();
}

/* Whether files may be read ahead: 0 if the program crashed when it did. */
int bloodparse_may_read_ahead(void) { return variables && !is_alone; }

/* Watches all threads from here to `bloodparse_ahead_ends`. Blood gives each a stack for signals. */
void bloodparse_ahead_begins(void) {
    struct sigaction action;
    memset(&action, 0, sizeof action);
    sigemptyset(&action.sa_mask);
    action.sa_flags = SA_ONSTACK;
    action.sa_handler = on_crash_ahead;
    settler = pthread_self();
    for (size_t i = 0; i < CRASHES; i++) sigaction(crashes[i], &action, &before_ahead[i]);
    __atomic_store_n(&is_ahead, 1, __ATOMIC_RELEASE);
}

void bloodparse_ahead_ends(void) {
    __atomic_store_n(&is_ahead, 0, __ATOMIC_RELEASE);
    for (size_t i = 0; i < CRASHES; i++) sigaction(crashes[i], &before_ahead[i], NULL);
}

/* For limits.c, before it says that a document is given up. From then on no page is given up any more. */
int bloodparse_may_start_over(void) {
    if (__atomic_exchange_n(&is_restarting, 1, __ATOMIC_ACQ_REL) != 0) return 0;
    __atomic_store_n(&is_starting_over, 1, __ATOMIC_RELEASE);
    return 1;
}

/* Nothing that a document had open is of use to the next program. */
static void keep_no_files(void) {
    long most = sysconf(_SC_OPEN_MAX);
    for (int fd = STDERR_FILENO + 1; fd < (most > 0 && most < 4096 ? most : 4096); fd++) {
        int flags = fcntl(fd, F_GETFD);
        if (flags >= 0) fcntl(fd, F_SETFD, flags | FD_CLOEXEC);
    }
}

/* For limits.c, while a batch reads files ahead: starts the program again at the first file that isn't written yet, and reads one after
   another from there on. Returns if no files are read ahead, or if it can't be done. */
void bloodparse_start_alone(void) {
    if (!__atomic_load_n(&is_ahead, __ATOMIC_ACQUIRE)) return;
    keep_no_files();
    list[listed] = 0;
    variables[variable_count] = ALONE;
    run_again();
}

/* Starts the program again for what comes after a document, with `input` in place of what `bloodparse_guard_input` was
   given, while the document is still at work in other threads. Returns only if it can't be done. */
void bloodparse_start_over(const void *input, size_t length) {
    if (!variables || !is_same_program()) return;
    keep_no_files();
    list[sizeof LIST - 1] = 0;
    is_past = 1;
    parts[0].at = input;
    parts[0].length = length;
    part_count = 1;
    if (keep_rest()) replace_program();
}

/* What reading the document took before the program started again because of its pages. */
uint64_t bloodparse_seconds_lost(void) { return all_seconds; }

/* 0, or why the page isn't to be drawn: 1 as it crashed the program, 2 as it took too long, 3 as others before it did. */
int bloodparse_undrawn(uint64_t number) {
    for (int i = 0; i < undrawn_count; i++) {
        if (undrawn[i].why == 3 ? undrawn[i].page < number : undrawn[i].page == number) return undrawn[i].why;
    }
    return 0;
}

/* Has the program keep the pages it gave up only until here. */
void bloodparse_forget_undrawn(void) {
    undrawn_count = 0;
    listed = sizeof LIST - 1;
    page_seconds = all_seconds = 0;
}

/* How many seconds of work a page may take. */
uint64_t bloodparse_drawing_limit(void) { return limit; }

/* Gets ready. Without this, or if it answers something else than 0, a crash ends the program as before. */
int bloodparse_guard_drawing(void) {
    size_t count = 0, kept = 0;
    const char *shorter = getenv("BLOODPARSE_DRAWING_SECONDS"); /* for scripts/check_draw_guard.py */
    if (shorter && atoi(shorter) > 0) limit = (uint64_t)atoi(shorter);
    begun = seconds_of(CLOCK_MONOTONIC);
    read_list();
    if (!arguments) return 1;
#ifdef __APPLE__
    uint32_t size = sizeof program;
    if (_NSGetExecutablePath(program, &size) != 0) return 1;
    memcpy(shared_name, "/bloodparse-", 12);
    shared_name[12 + put_number(shared_name + 12, (uint64_t)getpid())] = 0;
#else
    (void)shared_name;
    /* the same program also if another one has taken its place */
    strcpy(program, "/proc/self/exe");
    if (access(program, X_OK) != 0) return 1;
    if ((undrawn_count > 0 || getenv("BLOODPARSE_RESUME")) && arguments[0]) {
        /* which is its name then */
        const char *slash = strrchr(arguments[0], '/');
        prctl(PR_SET_NAME, slash ? slash + 1 : arguments[0], 0, 0, 0);
    }
#endif
    if (stat(program, &own_file) != 0) return 1;
    while (environ[count]) count++;
    variables = malloc((count + 4) * sizeof *variables);
    if (!variables) return 1;
    for (size_t i = 0; i < count; i++) {
        if (strncmp(environ[i], LIST, sizeof LIST - 1) != 0 && strncmp(environ[i], REST, sizeof REST - 1) != 0 && strcmp(environ[i], ALONE) != 0) variables[kept++] = environ[i];
    }
    memcpy(rest, REST, sizeof REST);
    variables[kept++] = list;
    variables[kept++] = rest;
    is_alone = getenv("BLOODPARSE_ONE_BY_ONE") != NULL;
    variable_count = kept;
    variables[kept++] = is_alone ? ALONE : NULL;
    variables[kept] = NULL;
    /* not for the programs that this one starts */
    const char *from = getenv("BLOODPARSE_RESUME");
    unsigned long long length;
    if (from && sscanf(from, "%d/%20llu", &resumed, &length) == 2) resumed_length = length; else resumed = -1;
    if (resumed >= 0) fcntl(resumed, F_SETFD, FD_CLOEXEC);
    /* the children of the program before are this one's, such as a LibreOffice that was stopped. It has none of its own yet */
    if (from) while (waitpid(-1, NULL, WNOHANG) > 0);
    unsetenv("BLOODPARSE_UNDRAWN");
    unsetenv("BLOODPARSE_RESUME");
    unsetenv("BLOODPARSE_ONE_BY_ONE");
    return 0;
}

/* Bytes from stdin that a new start needs again. The caller keeps them in place. */
int bloodparse_guard_input(const void *at, size_t length) {
    if (part_count == MOST_PARTS) return 1;
    if (part_count == 0) begun = seconds_of(CLOCK_MONOTONIC);
    parts[part_count].at = at;
    parts[part_count++].length = length;
    return 0;
}

void bloodparse_forget_input(void) {
    part_count = 0;
    memcpy(rest, REST, sizeof REST);
}

/* How many bytes the program that was here before left, or -1 if there was none. */
int64_t bloodparse_resumed_length(void) { return resumed >= 0 ? (int64_t)resumed_length : -1; }

/* Copies them to `to`, which has that many, and lets go of them. */
int bloodparse_take_resumed(void *to, size_t length) {
    int wrong = resumed < 0 || length != resumed_length;
    if (!wrong && length > 0) {
        void *from = mmap(NULL, length, PROT_READ, MAP_SHARED, resumed, 0);
        wrong = from == MAP_FAILED;
        if (!wrong) {
            memcpy(to, from, length);
            munmap(from, length);
        }
    }
    if (resumed >= 0) close(resumed);
    resumed = -1;
    return wrong;
}

/* Watches this thread from here to `bloodparse_drawing_ends`. */
void bloodparse_drawing_begins(uint64_t number) {
    static char stack[65536]; /* only one thread draws */
    struct sigaction action;
    stack_t own;
    if (!variables) return;
    bloodparse_watch_now();
    page = number;
    drawer = pthread_self();
    drawn_from = seconds_of(CLOCK_THREAD_CPUTIME_ID);
    memset(&action, 0, sizeof action);
    sigemptyset(&action.sa_mask);
    /* a page can also use up the stack */
    if (sigaltstack(NULL, &own) == 0 && (own.ss_flags & SS_DISABLE)) {
        own.ss_sp = stack;
        own.ss_size = sizeof stack;
        own.ss_flags = 0;
        sigaltstack(&own, NULL);
    }
    action.sa_flags = SA_ONSTACK;
    action.sa_handler = on_crash;
    for (size_t i = 0; i < CRASHES; i++) sigaction(crashes[i], &action, &before[i]);
    action.sa_flags = SA_ONSTACK | SA_RESTART;
    action.sa_handler = on_alarm;
    sigaction(SIGALRM, &action, NULL);
    is_drawing = 1;
    struct itimerval wait = {{0, 0}, {(time_t)limit, 0}};
    setitimer(ITIMER_REAL, &wait, NULL);
}

void bloodparse_drawing_ends(void) {
    struct itimerval none = {{0, 0}, {0, 0}};
    if (!variables) return;
    setitimer(ITIMER_REAL, &none, NULL);
    is_drawing = 0;
    /* on_alarm stays, and does nothing now: another thread may be about to pass a late alarm on */
    for (size_t i = 0; i < CRASHES; i++) sigaction(crashes[i], &before[i], NULL);
}
