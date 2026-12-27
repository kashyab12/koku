// Only the owner thread calls the adapter, except for sticky md_cancel.
// The reader holds the same lock as publication and removal of a live handle.
#include "../include/md_exact.h"
#include "bridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <time.h>
#ifdef _WIN32
#include <windows.h>
#include <fcntl.h>
#include <io.h>
static SRWLOCK lock = SRWLOCK_INIT;
static CONDITION_VARIABLE ready = CONDITION_VARIABLE_INIT;
#define LOCK() AcquireSRWLockExclusive(&lock)
#define UNLOCK() ReleaseSRWLockExclusive(&lock)
#define WAKE() WakeConditionVariable(&ready)
#define WAIT() SleepConditionVariableSRW(&ready, &lock, INFINITE, 0)
#define THREAD DWORD WINAPI
static uint64_t now_ms(void) {
    LARGE_INTEGER ticks, rate;
    if (!QueryPerformanceFrequency(&rate) || !QueryPerformanceCounter(&ticks)) abort();
    return (uint64_t)(ticks.QuadPart / rate.QuadPart) * 1000 +
           (ticks.QuadPart % rate.QuadPart) * 1000 / rate.QuadPart;
}
#else
#include <sys/mman.h>
#include <dlfcn.h>
#include <pthread.h>
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t ready = PTHREAD_COND_INITIALIZER;
#define LOCK() pthread_mutex_lock(&lock)
#define UNLOCK() pthread_mutex_unlock(&lock)
#define WAKE() pthread_cond_signal(&ready)
#define WAIT() pthread_cond_wait(&ready, &lock)
#define THREAD void *
static uint64_t now_ms(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
#endif

// Derive function pointers from the shared header.
#define API(X) X(md_open) X(md_close) X(md_cancel) X(md_wait) X(md_probe) X(md_tree) X(md_frame) X(md_send)
#define DECLARE(name) static __typeof__(&name) p_##name;
API(DECLARE)
DECLARE(md_open_exact_v1)
DECLARE(md_validate_exact_v1)
static uint64_t exact_window, exact_birth, exact_lifetime;

static md_session *session;
static uint32_t active, size;
static int ended, cancelled, exact, revoked;
static uint64_t started;
static uint8_t request[1024 * 1024];
static uint8_t *output;
static uint32_t allocated, used, width, height;

static void cancel_active(void) {
    if (!active || cancelled) return;
    cancelled = 1;
    if (exact) revoked = 1;
    if (session) p_md_cancel(session);
}

static THREAD reader(void *unused) {
    (void)unused;
    uint32_t header[2];
    while (fread(header, 1, sizeof header, stdin) == sizeof header) {
        uint32_t bytes = header[0], id = header[1];
        if (!bytes) {
            LOCK();
            if (!id) {
                revoked = 1;
                cancel_active();
            } else if (id == active) cancel_active();
            UNLOCK();
            continue;
        }
        if (!id || bytes > sizeof request) break;
        LOCK();
        int busy = active != 0;
        UNLOCK();
        if (busy || fread(request, 1, bytes, stdin) != bytes) break;
        LOCK();
        size = bytes;
        active = id;
        started = now_ms();
        cancelled = 0;
        WAKE();
        UNLOCK();
    }
    LOCK();
    cancel_active();
    ended = 1;
    UNLOCK();
    WAKE();
    return 0;
}

int32_t mw_start(void) {
    uint32_t little = 1;
    if (*(uint8_t *)&little != 1) goto error;
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    const wchar_t *path = _wgetenv(L"MD_ADAPTER");
    if (!path || !path[0] || path[1] != ':' || path[2] != L'\\') goto error;
    HMODULE lib = LoadLibraryExW(path, NULL, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
#define LOOKUP(name) GetProcAddress(lib, #name)
#else
    const char *path = getenv("MD_ADAPTER");
    if (!path || path[0] != '/') goto error;
    void *lib = dlopen(path, RTLD_LOCAL | RTLD_NOW);
#define LOOKUP(name) dlsym(lib, #name)
#endif
    if (!lib) goto error;
#define LOAD(name) if (!(p_##name = (__typeof__(&name))LOOKUP(name))) goto error;
    API(LOAD)
    p_md_validate_exact_v1 = (__typeof__(&md_validate_exact_v1))LOOKUP(md_validate_exact_v1);
    p_md_open_exact_v1 = (__typeof__(&md_open_exact_v1))LOOKUP(md_open_exact_v1);
#ifdef _WIN32
    HANDLE thread = CreateThread(NULL, 0, reader, NULL, 0, NULL);
    if (!thread) goto error;
    CloseHandle(thread);
#else
    pthread_t thread;
    if (pthread_create(&thread, NULL, reader, NULL)) goto error;
    pthread_detach(thread);
#endif
    return 1;
error:
    fputs("Expected MD_ADAPTER absolute path to a loadable v1 adapter and little endian host\n", stderr);
    exit(1);
}

// A string is a byte count including the terminator. Zero is NULL.
static uint32_t pos;
static int invalid;
static const char *strings[MW_MAX_STEPS * MW_STEP_STRINGS];
uint32_t mw_next(void) {
    LOCK();
    while (!active && !ended) WAIT();
    uint32_t id = active;
    UNLOCK();
    pos = invalid = used = width = height = 0;
    return id;
}
uint32_t mw_word(void) {
    uint32_t v = 0;
    if (size - pos < sizeof v) invalid = 1;
    else {
        memcpy(&v, request + pos, sizeof v);
        pos += sizeof v;
    }
    return v;
}
uint64_t mw_long(void) {
    uint64_t low = mw_word();
    return low | ((uint64_t)mw_word() << 32);
}
static int utf8(const uint8_t *s, uint32_t n) {
    for (uint32_t i = 0; i < n;) {
        uint32_t c = s[i++];
        if (!c) return 0;
        if (c < 128) continue;
        if (c < 194 || c > 244) return 0;
        int k = c < 224 ? 1 : c < 240 ? 2 : 3;
        uint32_t min = k == 1 ? 128 : k == 2 ? 2048 : 65536;
        c &= 63u >> k;
        while (k--) {
            if (i == n || (s[i] & 192) != 128) return 0;
            c = (c << 6) | (s[i++] & 63);
        }
        if (c < min || c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) return 0;
    }
    return 1;
}
int32_t mw_string(uint32_t slot) {
    if (slot >= sizeof strings / sizeof *strings) abort();
    strings[slot] = NULL;
    uint32_t n = mw_word();
    if (!n) return -1;
    if (n > size - pos || request[pos + n - 1] || !utf8(request + pos, n - 1)) {
        invalid = 1;
        return -1;
    }
    strings[slot] = (char *)request + pos;
    pos += n;
    return (int32_t)n - 1;
}
int32_t mw_complete(void) { return !invalid && pos == size; }
int32_t mw_revoked(void) {
    LOCK();
    int stop = revoked;
    UNLOCK();
    return stop;
}
int32_t mw_elapsed(void) {
    LOCK();
    int stop = cancelled;
    UNLOCK();
    uint64_t ms = now_ms() - started;
    return stop ? -1 : ms > INT_MAX ? INT_MAX : (int32_t)ms;
}
void mw_reply(int32_t status, int32_t cause, uint64_t generation, uint32_t verified) {
    LOCK();
    // Commit a read under the cancellation lock. A later revoke cannot
    // recall bytes already committed to the pipe.
    if (exact && cancelled && !verified && status >= MD_UNMET && session)
        status = MD_CANCELLED;
    if (exact && status < MD_UNMET) used = width = height = 0;
    uint32_t header[] = {active, (uint32_t)status, (uint32_t)cause, verified,
        (uint32_t)generation, (uint32_t)(generation >> 32), used, width, height};
    active = 0;
    UNLOCK();
    if (fwrite(header, 1, sizeof header, stdout) != sizeof header ||
        (status == MD_OK && used && fwrite(output, 1, used, stdout) != used) ||
        fflush(stdout)) _Exit(1);
}

int32_t mw_open(uint32_t pid, uint32_t flags, uint64_t window, uint64_t birth, uint64_t lifetime) {
    LOCK();
    exact = window != 0;
    int stop = cancelled || revoked;
    if (exact && stop) revoked = 1;
    UNLOCK();
    if (stop) return MD_CANCELLED;
#ifdef __linux__
    // AT-SPI Cache.GetItems includes other windows. Reject before opening
    // an adapter, including one with an otherwise valid exact grant.
    if (window) {
        const char *delta = getenv("MD_LINUX_DELTA");
        const char *graph = getenv("MD_LINUX_GRAPH");
        if ((delta && !strcmp(delta, "1")) || (graph && !strcmp(graph, "1")))
            return MD_UNSUPPORTED;
    }
#endif
    if (window && (!p_md_open_exact_v1 || !p_md_validate_exact_v1)) return MD_UNSUPPORTED;
    exact_window = window;
    exact_birth = birth;
    exact_lifetime = lifetime;
    md_session *s = NULL;
    int32_t r = window
        ? p_md_open_exact_v1((int32_t)pid, strings[0], flags, window, birth, lifetime, &s)
        : p_md_open((int32_t)pid, strings[0], flags, &s);
    if (r != MD_OK) return r;
    if (!s) return MD_UNKNOWN;
    LOCK();
    session = s;
    if (cancelled) p_md_cancel(s);
    UNLOCK();
    return r;
}
// A frame can be tens of MiB. Return its pages on close instead of relying
// on the heap allocator to evict them in a long-lived worker.
static void release_output(void) {
    if (!allocated) return;
#ifdef _WIN32
    if (!VirtualFree(output, 0, MEM_RELEASE)) abort();
#else
    if (munmap(output, allocated)) abort();
#endif
    output = NULL;
    allocated = 0;
}

void mw_close(void) {
    LOCK();
    md_session *s = session;
    session = NULL;
    if (exact) revoked = 1;
    UNLOCK();
    release_output();
    if (s) p_md_close(s);
}
// Only the owner reads identity fields. Never revive a lost grant.
int32_t mw_validate(void) {
    if (!exact_window) return MD_OK;
    int32_t r = p_md_validate_exact_v1(session, exact_window, exact_birth, exact_lifetime);
    LOCK();
    if (cancelled || revoked) r = MD_CANCELLED;
    if (r != MD_OK) {
        revoked = 1;
        if (r != MD_CANCELLED && r != MD_UNSUPPORTED) r = MD_STALE;
    }
    UNLOCK();
    return r;
}
static uint64_t observed;
int32_t mw_wait(uint64_t after, uint32_t timeout) {
    observed = 0;
    int32_t r = p_md_wait(session, after, timeout, &observed);
    return r == MD_OK ? mw_validate() : r;
}
uint64_t mw_generation(void) { return observed; }
int32_t mw_probe(uint32_t i) {
    return p_md_probe(session, strings[i], strings[i+1], strings[i+2]);
}
int32_t mw_send(uint64_t gen, uint32_t op, uint32_t i,
                uint32_t x, uint32_t y, uint32_t x2, uint32_t y2) {
    return p_md_send(session, gen, (int32_t)op, strings[i], strings[i+1], strings[i+2],
                     (int32_t)x, (int32_t)y, (int32_t)x2, (int32_t)y2);
}
int32_t mw_read(uint32_t frame, uint32_t cap) {
    if (cap > allocated) {
        // The adapter rewrites the whole reply. Growing needs no copy.
        release_output();
#ifdef _WIN32
        void *p = VirtualAlloc(NULL, cap, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
        if (!p) return MD_REFUSED;
#else
        void *p = mmap(NULL, cap, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
        if (p == MAP_FAILED) return MD_REFUSED;
#endif
        output = p;
        allocated = cap;
    }
    if (frame) {
        int32_t r = p_md_frame(session, output, cap, &width, &height);
        if (r == MD_OK) {
            uint64_t pixels = (uint64_t)width * height;
            if (!pixels || pixels > cap / 4) return MD_UNKNOWN;
            used = (uint32_t)pixels * 4;
        }
        return r;
    }
    int32_t r = p_md_tree(session, (char *)output, cap, &used);
    if (r == MD_OK && (used < 2 || used > cap || !utf8(output, used))) return MD_UNKNOWN;
    return r;
}
