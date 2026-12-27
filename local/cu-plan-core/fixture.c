// In-memory v1 adapter. One owner, one cancellable handle, no desktop.
#include "../../include/md_exact.h"
#include <sched.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { nodes = 1024, limit = 65536 };
struct md_session {
    atomic_int cancelled;
    uint64_t generation;
    int probes, sends, replaced, pinned;
    char mode[32], names[nodes][24], value[limit + 1], observed[limit + 1];
};

int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    if (pid != 42 || flags || strlen(title) >= 32) return MD_REFUSED;
    md_session *s = calloc(1, sizeof *s);
    if (!s) return MD_REFUSED;
    atomic_init(&s->cancelled, 0);
    strcpy(s->mode, title);
    s->generation = 1;
    for (int i = 0; i < nodes; ++i)
        snprintf(s->names[i], sizeof s->names[i], "Item%d", i);
    strcpy(s->names[nodes / 2], "Field");
    *out = s;
    return MD_OK;
}
int32_t md_open_exact_v1(int32_t pid, const char *title, uint32_t flags,
                         uint64_t w, uint64_t b, uint64_t l, md_session **out) {
    if (w != 1 || b != 2 || l != 3) return MD_STALE;
    return md_open(pid, title, flags, out);
}
int32_t md_validate_exact_v1(md_session *s, uint64_t w, uint64_t b, uint64_t l) {
    return !s->replaced && w == 1 && b == 2 && l == 3 ? MD_OK : MD_STALE;
}
void md_cancel(md_session *s) { atomic_store(&s->cancelled, 1); }
void md_close(md_session *s) {
    fprintf(stderr, "%d %d\n", s->probes, s->sends);
    free(s);
}
int32_t md_wait(md_session *s, uint64_t after, uint32_t timeout, uint64_t *gen) {
    (void)timeout;
    if (atomic_load(&s->cancelled)) return MD_CANCELLED;
    s->pinned = 0;
    *gen = s->generation;
    return after >= *gen ? MD_TIMEOUT : MD_OK;
}
static int mode(md_session *s, const char *name) { return !strcmp(s->mode, name); }
static int resolve(md_session *s, const char *role, const char *name) {
    if (strcmp(role, "textbox") && strcmp(role, "label")) return MD_UNSUPPORTED;
    int hits = 0;
    for (int i = 0; i < nodes; ++i) hits += !strcmp(s->names[i], name);
    if (hits > 1 || mode(s, "ambiguous")) return MD_REFUSED;
    return hits && !strcmp(name, "Field") ? MD_OK : MD_UNMET;
}
int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected) {
    ++s->probes;
    if (atomic_load(&s->cancelled)) return MD_CANCELLED;
    if ((mode(s, "cancel-pre") && !s->sends) || (mode(s, "cancel-verify") && s->sends)) {
        fputs("ready\n", stderr);
        fflush(stderr);
        while (!atomic_load(&s->cancelled)) sched_yield();
        return MD_CANCELLED;
    }
    if (mode(s, "late-pre")) {
        struct timespec delay = {0, 30000000};
        nanosleep(&delay, NULL);
    }
    if (expected && strlen(expected) > limit) return MD_REFUSED;
    int result = resolve(s, role, name);
    if (result != MD_OK) return result;
    if (s->pinned && strcmp(s->observed, s->value)) return MD_STALE;
    if (expected && strcmp(expected, s->value)) return MD_UNMET;
    s->pinned = 1;
    strcpy(s->observed, s->value);
    if (!s->sends) {
        if (mode(s, "duplicate")) strcpy(s->names[0], "Field");
        if (mode(s, "replace")) s->replaced = 1;
        if (mode(s, "stale")) ++s->generation;
        if (mode(s, "silent")) strcpy(s->value, "X");
    } else if (mode(s, "between")) {
        // After a valid verification, silently introduce another match.
        strcpy(s->names[0], "Field");
    } else if (mode(s, "fleeting")) {
        ++s->generation;
        s->value[0] = 0;
    }
    return MD_OK;
}
int32_t md_send(md_session *s, uint64_t gen, int32_t op, const char *role, const char *name,
                const char *v, int32_t x, int32_t y, int32_t dx, int32_t dy) {
    (void)x; (void)y; (void)dx; (void)dy;
    if (op != MD_SET || strcmp(role, "textbox") || strlen(v) > limit) return MD_REFUSED;
    if (resolve(s, role, name) != MD_OK) return MD_REFUSED;
    if (!s->pinned || gen != s->generation || s->replaced ||
        strcmp(s->observed, s->value)) return MD_STALE;
    if (atomic_load(&s->cancelled)) return MD_CANCELLED;
    s->pinned = 0;
    ++s->sends;
    ++s->generation;
    if (!mode(s, "noop")) strcpy(s->value, v);
    return mode(s, "lost") ? MD_UNKNOWN : MD_OK;
}
int32_t md_tree(md_session *s, char *out, uint32_t cap, uint32_t *used) {
    // Audit the controlled ASCII benchmark values independently of probe.
    if (strspn(s->value, "XY") != strlen(s->value)) return MD_UNSUPPORTED;
    const char fmt[] = "[{\"role\":\"textbox\",\"name\":\"Field\",\"value\":\"%s\"}]";
    *used = (uint32_t)snprintf(NULL, 0, fmt, s->value);
    if (cap <= *used) return MD_UNMET;
    snprintf(out, cap, fmt, s->value);
    return MD_OK;
}
int32_t md_frame(md_session *s, uint8_t *out, uint32_t cap, uint32_t *w, uint32_t *h) {
    (void)s; (void)out; (void)cap; (void)w; (void)h;
    return MD_UNSUPPORTED;
}
