#ifndef MD_COOPERATING_FIXTURE
#error "No general Linux window-to-AT-SPI proof. Build only via the fixture test."
#endif
// Keep the adapter's existing XID and destruction checks independent of the marker watch.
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

// A private queue keeps the adapter's destroyed() drain from consuming marker
// events. Subscribe on the granted XID before md_open starts resolving names.
#define WATCH_MASK (XCB_EVENT_MASK_PROPERTY_CHANGE | XCB_EVENT_MASK_STRUCTURE_NOTIFY)
G_DEFINE_AUTOPTR_CLEANUP_FUNC(XTarget, x_close)

static XTarget *watch_window(xcb_window_t id) {
    g_autoptr(XTarget) watch = g_new0(XTarget, 1);
    watch->id = id;
    watch->c = xcb_connect(NULL, NULL);
    uint32_t mask = WATCH_MASK;
    if (xcb_connection_has_error(watch->c) ||
        !checked(watch, xcb_change_window_attributes_checked(
                            watch->c, id, XCB_CW_EVENT_MASK, &mask)))
        return NULL;
    return g_steal_pointer(&watch);
}

static gboolean same_lifetime(XTarget *x, xcb_atom_t tag, uint64_t lifetime) {
    if (x->dead || !tag || xcb_connection_has_error(x->c))
        return FALSE;
    g_autofree xcb_get_window_attributes_reply_t *attrs =
        xcb_get_window_attributes_reply(x->c, xcb_get_window_attributes(x->c, x->id), NULL);
    if (!attrs || (attrs->your_event_mask & WATCH_MASK) != WATCH_MASK)
        return FALSE;
    // The reply fences all prior notifications on this connection. Drain
    // only queued events so unrelated traffic cannot extend the fence.
    g_autofree xcb_get_property_reply_t *reply = xcb_get_property_reply(
        x->c, xcb_get_property(x->c, FALSE, x->id, tag, XCB_ATOM_CARDINAL, 0, 2), NULL);
    xcb_generic_event_t *event;
    while ((event = xcb_poll_for_queued_event(x->c))) {
        uint8_t type = event->response_type & 127;
        xcb_property_notify_event_t *property = (xcb_property_notify_event_t *)event;
        gboolean lost = !type || type == XCB_DESTROY_NOTIFY ||
                        (type == XCB_PROPERTY_NOTIFY && property->window == x->id &&
                         property->atom == tag);
        free(event);
        if (lost)
            return FALSE;
    }
    uint32_t words[] = {(uint32_t)lifetime, (uint32_t)(lifetime >> 32)};
    return !xcb_connection_has_error(x->c) && reply && reply->type == XCB_ATOM_CARDINAL &&
           reply->format == 32 && !reply->bytes_after && reply->value_len == 2 &&
           !memcmp(xcb_get_property_value(reply), words, sizeof words);
}

typedef struct {
    uint64_t window, birth, lifetime;
    char *owner, *path;
    XTarget *watch;
    xcb_atom_t tag;
} Grant;

static void release_grant(gpointer data) {
    Grant *grant = data;
    x_close(grant->watch);
    g_free(grant->owner);
    g_free(grant->path);
    g_free(grant);
}

// Direct ABI reads also pass through guard(), without worker preflight.
gboolean fixture_lifetime_valid(md_session *s) {
    Grant *grant = g_object_get_data(G_OBJECT(s->cancel), "fixture-grant");
    if (!grant)
        return TRUE; // Legacy session or md_open still in progress.
    if (!s->x || s->x->dead || !same_lifetime(grant->watch, grant->tag, grant->lifetime)) {
        // guard() can detect loss before the bridge sees a successful
        // wait. Return stale once and cancel all subsequent operations.
        grant->watch->dead = TRUE;
        md_cancel(s);
        return FALSE;
    }
    return TRUE;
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
        !fixture_lifetime_valid(s) || destroyed(x)) {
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
    g_autoptr(XTarget) watch = watch_window(window);
    if (!watch)
        return MD_STALE;
    xcb_atom_t tag = atom(watch, "_MAKO_CU_LIFETIME_V1");
    if (!same_process(pid, birth) || !same_lifetime(watch, tag, lifetime))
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
    *grant = (Grant){window, birth, lifetime, g_strdup(target[0]), g_strdup(target[1]),
                     g_steal_pointer(&watch), tag};
    g_object_set_data_full(G_OBJECT(s->cancel), "fixture-grant", grant, release_grant);
    r = md_validate_exact_v1(s, window, birth, lifetime);
    if (r != MD_OK)
        md_close(s);
    else
        *out = s;
    return r;
}
