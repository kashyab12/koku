#ifndef MD_COOPERATING_FIXTURE
#error "No general Linux window-to-AT-SPI proof. Build only via the fixture test."
#endif
// Alternative translation unit for the Linux X11 adapter. Use the very
// connection and XID pinned by the adapter, including its DestroyNotify
// subscription. A second lookup by PID and title would prove the wrong thing.
#include "../platform/linux/x11.c"
#include "../include/md_exact.h"

static gboolean same_process(uint32_t pid, uint64_t birth) {
    g_autofree char *path = g_strdup_printf("/proc/%u/stat", pid);
    g_autofree char *stat = NULL;
    if (!g_file_get_contents(path, &stat, NULL, NULL))
        return FALSE;
    // Field 2 (comm) may contain spaces, newlines and closing parentheses.
    char *end = strrchr(stat, ')');
    if (!end || end[1] != ' ')
        return FALSE;
    g_auto(GStrv) fields = g_strsplit(end + 2, " ", 21);
    guint64 actual;
    return g_strv_length(fields) == 21 &&
           g_ascii_string_to_unsigned(fields[19], 10, 1, G_MAXUINT64, &actual, NULL) &&
           actual == birth;
}

static gboolean same_lifetime(XTarget *x, uint64_t lifetime) {
    xcb_atom_t tag = atom(x, "_MAKO_CU_LIFETIME_V1");
    if (!tag)
        return FALSE;
    g_autofree xcb_get_property_reply_t *reply = xcb_get_property_reply(
        x->c, xcb_get_property(x->c, FALSE, x->id, tag, XCB_ATOM_CARDINAL, 0, 2), NULL);
    uint32_t words[] = {(uint32_t)lifetime, (uint32_t)(lifetime >> 32)};
    return reply && reply->type == XCB_ATOM_CARDINAL && reply->format == 32 &&
           !reply->bytes_after && reply->value_len == 2 &&
           !memcmp(xcb_get_property_value(reply), words, sizeof words);
}

typedef struct {
    uint64_t window, birth, lifetime;
    char *owner, *path;
} Grant;

static void release_grant(gpointer data) {
    Grant *grant = data;
    g_free(grant->owner);
    g_free(grant->path);
    g_free(grant);
}

int32_t md_validate_exact_v1(md_session *s, uint64_t window, uint64_t birth, uint64_t lifetime) {
    if (!s || !s->x)
        return MD_UNSUPPORTED;
    XTarget *x = s->x;
    Grant *grant = g_object_get_data(G_OBJECT(s->cancel), "fixture-grant");
    if (!grant || grant->window != window || grant->birth != birth ||
        grant->lifetime != lifetime || g_strcmp0(grant->owner, s->owner) ||
        g_strcmp0(grant->path, s->window) || x->dead || x->id != window ||
        !same_process(x->process, birth) || x_validate(s, FALSE) != MD_OK ||
        !same_lifetime(x, lifetime) || destroyed(x)) {
        x->dead = TRUE;
        return MD_STALE;
    }
    return MD_OK;
}

// Called by the patched fixture driver after the last semantic lookup.
int fixture_dispatch_check(md_session *s, uint64_t generation) {
    Grant *grant = g_object_get_data(G_OBJECT(s->cancel), "fixture-grant");
    if (!grant)
        return MD_UNSUPPORTED;
    int r = guard(s, generation);
    if (r != MD_OK)
        return r;
    r = md_validate_exact_v1(s, grant->window, grant->birth, grant->lifetime);
    if (r != MD_OK)
        return r;
    return g_cancellable_is_cancelled(s->cancel) ? MD_CANCELLED : MD_OK;
}

int32_t md_open_exact_v1(int32_t pid, const char *title, uint32_t flags,
                         uint64_t window, uint64_t birth, uint64_t lifetime, md_session **out) {
    if (!out)
        return MD_REFUSED;
    *out = NULL;
    if (flags || pid <= 0 || !window || window > UINT32_MAX || !birth || !lifetime)
        return MD_REFUSED;
    // Direct ABI callers must respect the same window-only boundary.
    if (!g_strcmp0(g_getenv("MD_LINUX_DELTA"), "1") ||
        !g_strcmp0(g_getenv("MD_LINUX_GRAPH"), "1"))
        return MD_UNSUPPORTED;
    // Supplied independently by the trusted test parent, never derived
    // from the title lookup or from an observation by this adapter.
    const char *proof = g_getenv("MD_FIXTURE_GRANT");
    if (!proof)
        return MD_UNSUPPORTED;
    g_autofree char *prefix = g_strdup_printf("%d/%" G_GUINT64_FORMAT "/%" G_GUINT64_FORMAT
                                            "/%" G_GUINT64_FORMAT "/", pid, window, birth, lifetime);
    if (!g_str_has_prefix(proof, prefix))
        return MD_STALE;
    g_auto(GStrv) target = g_strsplit(proof + strlen(prefix), "|", 2);
    if (g_strv_length(target) != 2 || !g_dbus_is_unique_name(target[0]) ||
        !g_variant_is_object_path(target[1]))
        return MD_UNSUPPORTED;
    if (!same_process(pid, birth))
        return MD_STALE;
    md_session *s = NULL;
    int32_t r = md_open(pid, title, flags, &s);
    if (r != MD_OK)
        return r;
    if (s->edges || g_strcmp0(s->owner, target[0]) || g_strcmp0(s->window, target[1])) {
        md_close(s);
        return MD_UNSUPPORTED;
    }
    Grant *grant = g_new(Grant, 1);
    *grant = (Grant){window, birth, lifetime, g_strdup(target[0]), g_strdup(target[1])};
    g_object_set_data_full(G_OBJECT(s->cancel), "fixture-grant", grant, release_grant);
    r = md_validate_exact_v1(s, window, birth, lifetime);
    if (r != MD_OK)
        md_close(s);
    else
        *out = s;
    return r;
}
