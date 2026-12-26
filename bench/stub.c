/* ABI regression double. Contains no timing or OS input logic. */
#include "../include/md_driver.h"
#include <string.h>
struct md_session { int open; };
static md_session session;

int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    if (session.open || pid != 7 || strcmp(title, "Fixture") || flags) return MD_REFUSED;
    *out = &session;
    session.open = 1;
    return MD_OK;
}

void md_close(md_session *s) { s->open = 0; }

int32_t md_wait(md_session *s, uint64_t after, uint32_t ms, uint64_t *generation) {
    if (!s->open || after || ms) return MD_REFUSED;
    *generation = UINT64_C(1) << 40;
    return MD_OK;
}

int32_t md_tree(md_session *s, char *out, uint32_t cap, uint32_t *used) {
    const char tree[] = "[{\"name\":\"Entry\",\"role\":\"textbox\",\"value\":\"Start7\"}]";
    *used = sizeof(tree) - 1;
    if (cap < *used || !s->open) return MD_UNMET;
    memcpy(out, tree, *used);
    return MD_OK;
}

int32_t md_frame(md_session *s, uint8_t *out, uint32_t cap, uint32_t *w, uint32_t *h) {
    *w = 2;
    *h = 1;
    if (!s->open || cap < 8) return MD_UNMET;
    memcpy(out, (uint8_t[]){0, 0, 255, 255, 255, 0, 0, 255}, 8);
    return MD_OK;
}

int32_t md_send(md_session *s, uint64_t gen, int32_t op, const char *role, const char *name,
                const char *value, int32_t x, int32_t y, int32_t x2, int32_t y2) {
    if (!s->open || gen != (UINT64_C(1) << 40)) return MD_STALE;
    return op == MD_SET && !strcmp(role, "textbox") && !strcmp(name, "Entry") &&
        !strcmp(value, "Done7") && !x && !y && !x2 && !y2 ? MD_OK : MD_REFUSED;
}

/* The worker resolves every v1 symbol before accepting even a read-only task. */
void md_cancel(md_session *s) { s->open = 0; }

int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected) {
    (void)s;
    (void)role;
    (void)name;
    (void)expected;
    return MD_UNSUPPORTED;
}
