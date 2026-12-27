#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#endif
// Deterministic v1 adapter. A probe can inspect the send count even after
// uncertain delivery. No desktop APIs or user files.
#include "../include/md_exact.h"
#include <stdatomic.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <sched.h>
#include <time.h>
#endif

struct md_session {
    atomic_int cancelled;
    uint64_t gen;
    int sends, op, delayed, fault, large;
};
int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    if (pid != 42 || (strcmp(title, "Fixture") && strcmp(title, "1080p")) || flags) return MD_REFUSED;
    *out = calloc(1, sizeof(md_session));
    if (!*out) return MD_REFUSED;
    atomic_init(&(*out)->cancelled, 0);
    (*out)->large = !strcmp(title, "1080p");
    (*out)->gen = 0x20000000000001ULL;
    return MD_OK;
}
#ifdef MD_FAKE_EXACT
int32_t md_validate_exact_v1(md_session *s, uint64_t window, uint64_t birth, uint64_t lifetime) {
    return s->fault == 11 || window != 0x10000000000001ULL || birth != 0x20000000000002ULL ||
        lifetime != 0x8000000000000003ULL ? MD_STALE : MD_OK;
}
int32_t md_open_exact_v1(int32_t pid, const char *title, uint32_t flags,
                         uint64_t window, uint64_t birth, uint64_t lifetime,
                         md_session **out) {
    *out = NULL;
    int32_t r = md_open(pid, title, flags, out);
    if (r != MD_OK) return r;
    r = md_validate_exact_v1(*out, window, birth, lifetime);
    if (r != MD_OK) { md_close(*out); *out = NULL; }
    return r;
}
#endif
void md_close(md_session *s) { free(s); }
void md_cancel(md_session *s) { atomic_store(&s->cancelled, 1); }
int32_t md_wait(md_session *s, uint64_t after, uint32_t timeout, uint64_t *gen) {
    if (atomic_load(&s->cancelled)) return MD_CANCELLED;
    if (s->fault == 9) { *gen = 1; return MD_OK; }
    if (after && s->delayed) {
        s->op = s->delayed;
        s->delayed = 0;
        ++s->gen;
    }
    if (after >= s->gen) {
        if (timeout >= 5000) {
            fputs("waiting\n", stderr);
            fflush(stderr);
            while (!atomic_load(&s->cancelled)) {
#ifdef _WIN32
                SwitchToThread();
#else
                sched_yield();
#endif
            }
            return MD_CANCELLED;
        }
        return MD_TIMEOUT;
    }
    *gen = s->gen;
    return MD_OK;
}
static void overrun(void) {
#ifdef _WIN32
    Sleep(30);
#else
    struct timespec delay = {0, 30000000};
    nanosleep(&delay, NULL);
#endif
}
int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected) {
    if (atomic_load(&s->cancelled)) return MD_CANCELLED;
    if (strcmp(role, "label")) return MD_UNMET;
    if (!strcmp(name, "replace")) { s->fault = 11; return MD_OK; }
    if (!strcmp(name, "slow")) { overrun(); return MD_OK; }
    if (!strcmp(name, "race")) { ++s->gen; return MD_OK; }
    if (!strcmp(name, "torn")) { s->fault = 8; return MD_OK; }
    if (!strcmp(name, "regress")) { s->fault = 9; return MD_OK; }
    int count = !strcmp(name, "count");
    if (!count && strcmp(name, "op")) return MD_UNMET;
    if (!count && s->fault == 10) {
        s->fault = 0;
        ++s->gen;
        s->op = 0;
        return MD_OK;
    }
    if (!count && s->fault == 7) return MD_REFUSED;
    char buf[32];
    snprintf(buf, sizeof buf, "%d", count ? s->sends : s->op);
    return !expected || !strcmp(buf, expected) ? MD_OK : MD_UNMET;
}
int32_t md_tree(md_session *s, char *out, uint32_t cap, uint32_t *used) {
    const char tree[] = "[{\"role\":\"label\",\"name\":\"op\"}]";
    *used = sizeof tree - 1;
    if (s->fault == 8) ++s->gen;
    if (cap < *used) return MD_UNMET;
    memcpy(out, tree, *used);
    return MD_OK;
}
int32_t md_frame(md_session *s, uint8_t *out, uint32_t cap, uint32_t *w, uint32_t *h) {
    if (s->large) {
        *w = 1920;
        *h = 1080;
        if (cap < 1920 * 1080 * 4) return MD_UNMET;
        memset(out, 42, 1920 * 1080 * 4);
        return MD_OK;
    }
    *w = 2;
    *h = 1;
    if (s->fault == 8) { *w = *h = UINT32_MAX; return MD_OK; }
    if (cap < 8) return MD_UNMET;
    memcpy(out, "BGRA\0\r\n!", 8);
    return MD_OK;
}
int32_t md_send(md_session *s, uint64_t generation, int32_t op,
                const char *role, const char *name, const char *v,
                int32_t x, int32_t y, int32_t dx, int32_t dy) {
    if (generation != s->gen) return MD_STALE;
    if (atomic_load(&s->cancelled)) return MD_CANCELLED;
    if (op <= 2 && (strcmp(role, "button") || strcmp(name, "Go"))) return MD_REFUSED;
    if (op == MD_SET && strcmp(v, "")) return MD_REFUSED;
    if (op == MD_KEY && strcmp(v, "Control+A")) return MD_REFUSED;
    if ((op >= 3 && op <= 5) || op == 8) {
        if (x != 2 || y != 3) return MD_REFUSED;
        if (op == MD_DRAG && (dx != 5 || dy != 6)) return MD_REFUSED;
        if (op == MD_SCROLL && (dx != -4 || dy != 5)) return MD_REFUSED;
    }
    if (v && !strcmp(v, "unsupported")) return MD_UNSUPPORTED;
    ++s->sends;
    ++s->gen;
    if (v && !strcmp(v, "delay")) { s->delayed = op; return MD_OK; }
    if (v && !strcmp(v, "noop")) return MD_OK;
    if (v && !strcmp(v, "fleeting")) s->fault = 10;
    if (v && !strcmp(v, "blind")) s->fault = 7;
    s->op = op;
    if (v && !strcmp(v, "slow")) overrun();
    if (v && !strcmp(v, "lost")) return MD_UNKNOWN;
    if (v && !strcmp(v, "late")) return MD_TIMEOUT;
    return MD_OK;
}
