#include <atspi/atspi-constants.h>
#include "internal.h"
#include <json-glib/json-glib.h>
#include <stdint.h>
#include <string.h>

#define SPI "org.a11y.atspi."
#define ACC SPI "Accessible"
#define ROOT "/org/a11y/atspi/accessible/root"
#define BUS "org.freedesktop.DBus"
#define REG SPI "Registry"
#define HAS(bits, state) ((bits) & (UINT64_C(1) << ATSPI_STATE_##state))
#define LIMIT 65536

static GVariant *rpc(GDBusConnection *bus, GCancellable *cancel, int timeout, const char *owner,
                     const char *path, const char *iface, const char *method, GVariant *params,
                     const char *type, GError **error) {
    return g_dbus_connection_call_sync(bus, owner, path, iface, method, params,
                                       G_VARIANT_TYPE(type), G_DBUS_CALL_FLAGS_NONE, timeout,
                                       cancel, error);
}
static GVariant *call_full(md_session *s, const char *owner, const char *path, const char *iface,
                           const char *method, GVariant *params, const char *type, GError **error) {
    gint64 left = (s->deadline - g_get_monotonic_time()) / 1000;
    if (left <= 0) {
        if (params)
            g_variant_unref(g_variant_ref_sink(params));
        return NULL;
    }
    return rpc(s->bus, s->cancel, MIN(left, 1500), owner, path, iface, method, params, type, error);
}
static GVariant *call(md_session *s, const char *owner, const char *path, const char *iface,
                      const char *method, GVariant *params, const char *type) {
    return call_full(s, owner, path, iface, method, params, type, NULL);
}
static GVariant *children(md_session *s, const char *owner, const char *path) {
    g_autoptr(GVariant) r = call(s, owner, path, ACC, "GetChildren", NULL, "(a(so))");
    return r ? g_variant_get_child_value(r, 0) : NULL;
}
static GDBusConnection *open_bus(void) {
    g_autofree char *address_string =
        g_dbus_address_get_for_bus_sync(G_BUS_TYPE_SESSION, NULL, NULL);
    if (!address_string)
        return NULL;
    g_autoptr(GDBusConnection) session =
        g_dbus_connection_new_for_address_sync(address_string,
                                               G_DBUS_CONNECTION_FLAGS_AUTHENTICATION_CLIENT |
                                                   G_DBUS_CONNECTION_FLAGS_MESSAGE_BUS_CONNECTION,
                                               NULL, NULL, NULL);
    if (!session)
        return NULL;
    g_autoptr(GVariant) address = rpc(session, NULL, 1500, "org.a11y.Bus", "/org/a11y/bus",
                                      "org.a11y.Bus", "GetAddress", NULL, "(s)", NULL);
    if (!address)
        return NULL;
    const char *uri;
    g_variant_get(address, "(&s)", &uri);
    GDBusConnection *bus =
        g_dbus_connection_new_for_address_sync(uri,
                                               G_DBUS_CONNECTION_FLAGS_AUTHENTICATION_CLIENT |
                                                   G_DBUS_CONNECTION_FLAGS_MESSAGE_BUS_CONNECTION,
                                               NULL, NULL, NULL);
    if (bus)
        g_dbus_connection_set_exit_on_close(bus, FALSE);
    return bus;
}
static int locate_app(md_session *s, int32_t pid) {
    g_autoptr(GVariant) apps = children(s, SPI "Registry", ROOT);
    if (!apps)
        return MD_UNKNOWN;
    GVariantIter it;
    g_variant_iter_init(&it, apps);
    const char *owner, *path;
    while (g_variant_iter_next(&it, "(&s&o)", &owner, &path)) {
        if (!g_dbus_is_unique_name(owner))
            return MD_REFUSED;
        g_autoptr(GVariant) id =
            call(s, BUS, "/org/freedesktop/DBus", BUS, "GetConnectionUnixProcessID",
                 g_variant_new("(s)", owner), "(u)");
        if (!id)
            return MD_UNKNOWN;
        guint32 actual;
        g_variant_get(id, "(u)", &actual);
        if (actual != (guint32)pid)
            continue;
        if (s->owner || strcmp(path, ROOT))
            return MD_REFUSED;
        s->owner = g_strdup(owner);
    }
    return s->owner != NULL;
}

static gboolean valid(const char *p) {
    return p && strlen(p) <= LIMIT && g_utf8_validate(p, -1, NULL);
}
static int failure(md_session *s) {
    if (g_cancellable_is_cancelled(s->cancel))
        return MD_CANCELLED;
    return g_get_monotonic_time() >= s->deadline ? MD_TIMEOUT : MD_UNKNOWN;
}

static GVariant *property(md_session *s, const char *path, const char *iface, const char *key,
                          const GVariantType *type) {
    g_autoptr(GVariant) r =
        call(s, s->owner, path, BUS ".Properties", "Get", g_variant_new("(ss)", iface, key), "(v)");
    if (!r)
        return NULL;
    g_autoptr(GVariant) v = NULL;
    g_variant_get(r, "(v)", &v);
    return g_variant_is_of_type(v, type) ? g_steal_pointer(&v) : NULL;
}
// Pipeline read-only calls for a bounded set of siblings. All callbacks complete
// on the handle's context before stack storage or borrowed paths can expire.
typedef struct {
    guint *pending;
    GVariant *reply;
} Read;
typedef struct {
    const char *path;
    Read role, state, name, children;
    const char *deferred_role;
} Node;
enum { BATCH_SIZE = 16 };
struct PathPlan {
    guint count;
    char *paths[BATCH_SIZE];
    guint depth[BATCH_SIZE];
    const char *roles[BATCH_SIZE];
};
static void free_plan(PathPlan *plan) {
    for (guint i = 0; i < plan->count; ++i)
        g_free(plan->paths[i]);
    g_free(plan);
}
G_DEFINE_AUTOPTR_CLEANUP_FUNC(PathPlan, free_plan)
typedef struct {
    Node nodes[BATCH_SIZE];
    guint count, index, pending;
    gboolean exhausted;
} Batch;
static void clear_batch(Batch *batch) {
    for (guint i = 0; i < batch->count; i++) {
        Node *n = &batch->nodes[i];
        g_clear_pointer(&n->role.reply, g_variant_unref);
        g_clear_pointer(&n->state.reply, g_variant_unref);
        g_clear_pointer(&n->name.reply, g_variant_unref);
        g_clear_pointer(&n->children.reply, g_variant_unref);
    }
    batch->index = batch->count = 0;
}
G_DEFINE_AUTO_CLEANUP_CLEAR_FUNC(Batch, clear_batch)
static void receive(GObject *bus, GAsyncResult *result, gpointer data) {
    Read *read = data;
    read->reply = g_dbus_connection_call_finish(G_DBUS_CONNECTION(bus), result, NULL);
    --*read->pending;
}
static void request(md_session *s, Batch *batch, Read *read, const char *path, const char *iface,
                    const char *method, GVariant *params, const char *type, int timeout) {
    read->pending = &batch->pending;
    ++batch->pending;
    g_dbus_connection_call(s->bus, s->owner, path, iface, method, params, G_VARIANT_TYPE(type),
                           G_DBUS_CALL_FLAGS_NONE, timeout, s->cancel, receive, read);
}
static int submit(md_session *s, Batch *batch, gboolean descend, Read *roots) {
    int timeout = MIN((s->deadline - g_get_monotonic_time()) / 1000, 1500);
    if (timeout <= 0)
        return MD_TIMEOUT;
    g_main_context_push_thread_default(s->context);
    if (roots)
        request(s, batch, roots, descend ? s->window : ROOT, ACC, "GetChildren", NULL,
                "(a(so))", timeout);
    for (guint i = 0; i < batch->count; i++) {
        Node *n = &batch->nodes[i];
        request(s, batch, &n->role, n->path, ACC, "GetRole", NULL, "(u)", timeout);
        request(s, batch, &n->state, n->path, ACC, "GetState", NULL, "(au)", timeout);
        if (!n->deferred_role)
            request(s, batch, &n->name, n->path, BUS ".Properties", "Get",
                    g_variant_new("(ss)", ACC, "Name"), "(v)", timeout);
        if (descend)
            request(s, batch, &n->children, n->path, ACC, "GetChildren", NULL, "(a(so))", timeout);
    }
    while (batch->pending)
        g_main_context_iteration(s->context, TRUE);
    g_main_context_pop_thread_default(s->context);
    return MD_OK;
}
static int fetch(md_session *s, Batch *batch, GVariantIter *it, gboolean descend,
                 const char *defer) {
    clear_batch(batch);
    if (batch->exhausted)
        return MD_UNMET;
    const char *owner, *path;
    while (batch->count < G_N_ELEMENTS(batch->nodes) &&
           g_variant_iter_next(it, "(&s&o)", &owner, &path)) {
        if (strcmp(owner, s->owner))
            return MD_REFUSED;
        batch->nodes[batch->count].deferred_role = defer;
        batch->nodes[batch->count++].path = path;
    }
    batch->exhausted = batch->count < G_N_ELEMENTS(batch->nodes);
    if (!batch->count)
        return MD_UNMET;
    return submit(s, batch, descend, NULL);
}
static const char *kind(guint32 role);
static int decode_state(GVariant *words, guint64 *state) {
    gsize n;
    const guint32 *p = g_variant_get_fixed_array(words, &n, sizeof *p);
    if (n < 2)
        return MD_UNKNOWN;
    *state = p[0] | ((guint64)p[1] << 32);
    if (HAS(*state, DEFUNCT) || HAS(*state, STALE))
        return MD_REFUSED;
    return MD_OK;
}
static int inspect(md_session *s, Node *node, guint32 *role, guint64 *state, char **name) {
    if (!node->role.reply || !node->state.reply || (!node->deferred_role && !node->name.reply))
        return failure(s);
    g_variant_get(node->role.reply, "(u)", role);
    g_autoptr(GVariant) words = g_variant_get_child_value(node->state.reply, 0);
    int r = decode_state(words, state);
    if (r != MD_OK)
        return r;
    if (*role == ATSPI_ROLE_PASSWORD_TEXT) {
        *name = g_strdup("");
        return MD_OK;
    }
    if (node->deferred_role) {
        // Only a fresh role can rule this node out. A changed role on the
        // same path might introduce a second match, even without an event.
        if (strcmp(node->deferred_role, kind(*role)))
            return MD_OK;
        g_autoptr(GVariant) live =
            property(s, node->path, ACC, "Name", G_VARIANT_TYPE_STRING);
        if (!live)
            return failure(s);
        *name = g_variant_dup_string(live, NULL);
        return valid(*name) ? MD_OK : MD_REFUSED;
    }
    g_autoptr(GVariant) v = NULL;
    g_variant_get(node->name.reply, "(v)", &v);
    if (!g_variant_is_of_type(v, G_VARIANT_TYPE_STRING))
        return MD_UNKNOWN;
    *name = g_variant_dup_string(v, NULL);
    return valid(*name) ? MD_OK : MD_REFUSED;
}
// Submit the enumeration first. Its reply, not the predicted paths, decides
// which nodes belong to this scan.
static int enumerate(md_session *s, Batch *batch, gboolean descend, GVariant **list) {
    Read roots = {0};
    int r = submit(s, batch, descend, &roots);
    if (r != MD_OK)
        return r;
    g_autoptr(GVariant) reply = roots.reply;
    if (!reply)
        return failure(s);
    *list = g_variant_get_child_value(reply, 0);
    return MD_OK;
}
// Transition probes only observe top-level metadata. They cannot retarget
// a binding, grant input or read another window's children.
enum Top { BIND, CURRENT, TITLE, OPENED, CLOSED };
static int top(md_session *s, enum Top mode, gboolean foreground, const char *expected) {
    g_auto(Batch) batch = {0};
    g_autoptr(GVariant) list = NULL;
    if (s->pipeline && s->single_window) {
        batch.nodes[batch.count++].path = s->window;
        int r = enumerate(s, &batch, FALSE, &list);
        if (r != MD_OK)
            return r;
        const char *owner, *path;
        if (g_variant_n_children(list) == 1) {
            g_variant_get_child(list, 0, "(&s&o)", &owner, &path);
            batch.exhausted = !strcmp(owner, s->owner) && !strcmp(path, s->window);
        }
        // If any window changed, inspect the whole list including new modals.
        if (!batch.exhausted)
            clear_batch(&batch);
    } else {
        list = children(s, s->owner, ROOT);
    }
    if (!list)
        return failure(s);
    if (g_variant_n_children(list) > 256)
        return MD_REFUSED;
    // The disappearing dialog may already be defunct. Until the parent is
    // alone there is no positive close result, so don't query dying objects.
    if (mode == CLOSED && g_variant_n_children(list) == 2) {
        gboolean parent = FALSE, dialog = FALSE;
        for (int i = 0; i < 2; ++i) {
            const char *owner, *path;
            g_variant_get_child(list, i, "(&s&o)", &owner, &path);
            if (strcmp(owner, s->owner))
                return MD_REFUSED;
            parent |= !strcmp(path, s->parent);
            dialog |= !strcmp(path, s->window);
        }
        return parent && dialog ? MD_UNMET : MD_STALE;
    }
    GVariantIter it;
    g_variant_iter_init(&it, list);
    s->single_window = g_variant_n_children(list) == 1;
    g_autofree char *found = NULL;
    g_autofree char *frame = NULL, *title = NULL, *dialog = NULL;
    gboolean active = FALSE, dialog_active = FALSE, original = FALSE;
    const gboolean pair = mode == OPENED || mode == CLOSED || s->parent;
    for (;;) {
        if (batch.index == batch.count) {
            int status = fetch(s, &batch, &it, FALSE, NULL);
            if (status == MD_UNMET)
                break;
            if (status != MD_OK)
                return status;
        }
        Node *node = &batch.nodes[batch.index++];
        const char *path = node->path;
        guint32 role;
        guint64 state;
        g_autofree char *name = NULL;
        int r = inspect(s, node, &role, &state, &name);
        if (r != MD_OK)
            return r;
        gboolean modal = HAS(state, MODAL) != 0;
        gboolean is_dialog = role == ATSPI_ROLE_DIALOG || role == ATSPI_ROLE_FILE_CHOOSER;
        gboolean is_frame = role == ATSPI_ROLE_FRAME || role == ATSPI_ROLE_WINDOW;
        if (modal) {
            if (!is_dialog || dialog || !(s->flags & MD_ALLOW_FOREGROUND) ||
                (!pair && (mode != BIND || strcmp(name, s->title))))
                return MD_REFUSED;
            dialog = g_strdup(path);
            dialog_active = HAS(state, ACTIVE) && HAS(state, VISIBLE) && HAS(state, SHOWING);
        } else if (is_frame && HAS(state, VISIBLE)) {
            if (!frame) {
                frame = g_strdup(path);
                title = g_strdup(name);
                active = HAS(state, ACTIVE) && HAS(state, SHOWING);
            } else if (pair)
                return MD_REFUSED;
        }
        if (mode == TITLE && !strcmp(name, s->title)) {
            if (strcmp(path, s->window) || !is_frame || !HAS(state, VISIBLE))
                return MD_REFUSED;
            original = TRUE;
        }
        const char *target = mode == TITLE || mode == OPENED ? expected : s->title;
        if (strcmp(name, target))
            continue;
        if (found || (!is_frame && !modal) || !HAS(state, VISIBLE) ||
            (foreground && !HAS(state, ACTIVE)))
            return MD_REFUSED;
        found = g_strdup(path);
    }
    if (mode == TITLE) {
        if (dialog || s->parent)
            return MD_REFUSED;
        if (found && strcmp(found, s->window))
            return MD_REFUSED;
        return found ? MD_OK : original ? MD_UNMET : MD_STALE;
    }
    if (mode == OPENED) {
        if (s->parent || g_strcmp0(frame, s->window) || g_strcmp0(title, s->title))
            return MD_STALE;
        if (!dialog)
            return MD_UNMET;
        if (g_strcmp0(found, dialog) || g_variant_n_children(list) != 2)
            return MD_REFUSED;
        return dialog_active && !active ? MD_OK : MD_UNMET;
    }
    if (s->parent) {
        if (g_strcmp0(frame, s->parent) || g_strcmp0(title, s->parent_title))
            return MD_STALE;
        if (mode == CLOSED) {
            if (found || dialog || g_variant_n_children(list) != 1)
                return MD_REFUSED;
            return active ? MD_OK : MD_UNMET;
        }
        if (g_strcmp0(dialog, s->window) || g_variant_n_children(list) != 2)
            return MD_STALE;
        if (!dialog_active || active)
            return MD_REFUSED;
    }
    if (mode != BIND)
        return found && !strcmp(found, s->window) ? MD_OK : MD_STALE;
    if (!found)
        return MD_UNMET;
    if (dialog) {
        if (!frame || !dialog_active || active || g_variant_n_children(list) != 2 ||
            strcmp(dialog, found))
            return MD_REFUSED;
        s->parent = g_steal_pointer(&frame);
        s->parent_title = g_steal_pointer(&title);
    }
    s->window = g_steal_pointer(&found);
    return MD_OK;
}

// One graph per bound GTK window. Its owner and window path are immutable
// for the life of the handle. Index only digests, never text or passwords.
// A digest can schedule a read or invalidate a plan, never prove a match.
typedef struct {
    char *path, *parent, *selector;
    guint slot, role;
    gboolean dirty, subtree;
} Vertex;

struct WindowGraph {
    GHashTable *nodes, *selectors;
    gboolean reset;
    guint hits;
    uint64_t generation;
    char *key_role, *key_name, *key_path, *key_value;
    uint64_t key_generation;
};

static void free_vertex(gpointer data) {
    Vertex *v = data;
    g_free(v->path);
    g_free(v->parent);
    g_free(v->selector);
    g_free(v);
}

static GHashTable *vertices(void) {
    return g_hash_table_new_full(g_str_hash, g_str_equal, NULL, free_vertex);
}

static WindowGraph *new_graph(void) {
    WindowGraph *g = g_new0(WindowGraph, 1);
    g->nodes = vertices();
    g->selectors = g_hash_table_new_full(g_str_hash, g_str_equal, g_free,
                                          (GDestroyNotify)g_ptr_array_unref);
    return g;
}

static void free_graph(WindowGraph *g) {
    g_hash_table_unref(g->selectors);
    g_hash_table_unref(g->nodes);
    g_free(g->key_role);
    g_free(g->key_name);
    g_free(g->key_path);
    g_free(g->key_value);
    g_free(g);
}

static void invalidate(WindowGraph *g, const char *path, const char *iface, const char *signal) {
    if (strcmp(iface, SPI "Event.Object")) {
        if (!strcmp(iface, SPI "Cache") || !strcmp(iface, SPI "Event.Window") ||
            !strcmp(iface, BUS))
            g->reset = TRUE;
        return;
    }
    // Coalesce repeated notifications. Bounds still invalidate the action
    // generation. Text and names are always checked against live replies.
    if (!strcmp(signal, "BoundsChanged") || !strcmp(signal, "TextChanged") ||
        !strcmp(signal, "TextCaretMoved"))
        return;
    Vertex *v = g_hash_table_lookup(g->nodes, path);
    if (v) {
        v->dirty = TRUE;
        if (!strcmp(signal, "ChildrenChanged"))
            v->subtree = TRUE;
    }
}

static char *selector_key(const char *role, const char *name) {
    g_autofree char *hash = g_compute_checksum_for_string(G_CHECKSUM_SHA256, name, -1);
    return g_strconcat(role, "/", hash, NULL);
}

static void unindex(WindowGraph *g, Vertex *v) {
    if (!v->selector)
        return;
    GPtrArray *matches = g_hash_table_lookup(g->selectors, v->selector);
    g_ptr_array_remove_fast(matches, v);
    if (!matches->len)
        g_hash_table_remove(g->selectors, v->selector);
}

// Commit only completed traversals. Preserve unaffected vertices and
// selector buckets. Missing paths include descendants of hidden branches.
static void reconcile(md_session *s, GHashTable *seen, GHashTable *changes) {
    WindowGraph *g = s->graph;
    gboolean changed = FALSE;
    GHashTableIter it;
    gpointer data;
    g_hash_table_iter_init(&it, g->nodes);
    while (g_hash_table_iter_next(&it, NULL, &data)) {
        Vertex *v = data;
        if (!g_hash_table_contains(seen, v->path)) {
            changed = TRUE;
            unindex(g, v);
            g_hash_table_remove(s->edges, v->path);
            g_hash_table_iter_remove(&it);
        }
    }
    g_hash_table_iter_init(&it, changes);
    while (g_hash_table_iter_next(&it, NULL, &data)) {
        Vertex *v = data;
        Vertex *old = g_hash_table_lookup(g->nodes, v->path);
        if (!old || old->slot != v->slot || old->role != v->role ||
            strcmp(old->parent, v->parent) ||
            (old->selector && v->selector && strcmp(old->selector, v->selector)))
            changed = TRUE;
        if (old)
            unindex(g, old);
        g_hash_table_iter_steal(&it);
        g_hash_table_replace(g->nodes, v->path, v);
        if (v->selector) {
            GPtrArray *matches = g_hash_table_lookup(g->selectors, v->selector);
            if (!matches) {
                matches = g_ptr_array_new();
                g_hash_table_insert(g->selectors, g_strdup(v->selector), matches);
            }
            g_ptr_array_add(matches, v);
        }
    }
    if (changed && g->generation == s->generation)
        ++s->generation;
    g->generation = s->generation;
    g->reset = FALSE;
    g->hits = 0;
}

// Only this session's owner drains the private context, including on shutdown.
static void event(GDBusConnection *bus, const char *sender, const char *path, const char *iface,
                  const char *signal, GVariant *params, gpointer data) {
    (void)bus;
    (void)sender;
    md_session *s = data;
    if (s->graph)
        invalidate(s->graph, path, iface, signal);
    if (!strcmp(iface, BUS))
        s->lost = TRUE;
    if (s->edges) {
        if (!strcmp(iface, SPI "Cache"))
            ++s->generation;
        if (s->lost || !strcmp(iface, SPI "Event.Window") || !strcmp(iface, SPI "Cache"))
            g_hash_table_remove_all(s->edges);
        else if (!strcmp(signal, "ChildrenChanged"))
            g_hash_table_remove(s->edges, path);
    }
    if (!g_str_has_prefix(iface, SPI "Event."))
        return;
    ++s->generation;
    if ((s->transitions || s->toggle_path) &&
        !strcmp(iface, SPI "Event.Object") && !strcmp(signal, "StateChanged") &&
        g_variant_is_of_type(params, G_VARIANT_TYPE("(siiva{sv})"))) {
        const char *detail;
        gint32 checked;
        g_variant_get_child(params, 0, "&s", &detail);
        g_variant_get_child(params, 1, "i", &checked);
        if (!strcmp(detail, "checked")) {
            if (!g_strcmp0(path, s->toggle_path))
                s->toggle_phase = checked ? 1 : s->toggle_phase == 1 ? 2 : 0;
            // A shortcut may release before the first layout of the
            // unpressed state. This hint never counts as cycle evidence.
            if (s->transitions && !checked)
                s->bounds_at = s->burst_at = g_get_monotonic_time();
        }
    }
    if (s->transitions && !strcmp(iface, SPI "Event.Object") && !strcmp(signal, "BoundsChanged")) {
        // Count separate allocations, not the parent chain in a single burst.
        gint64 now = g_get_monotonic_time();
        if (now - s->bounds_at >= 4000) {
            if (s->bounds_at && now - s->bounds_at <= 40000)
                s->burst_at = now;
            s->bounds_at = now;
        }
    }
    if (!s->track_layout || strcmp(iface, SPI "Event.Object"))
        return;
    if (!strcmp(signal, "TextChanged")) {
        g_free(s->changed_path);
        s->changed_path = valid(path) ? g_strdup(path) : NULL;
        s->changed_at = g_get_monotonic_time();
    } else if (!strcmp(signal, "BoundsChanged") && !g_strcmp0(path, s->changed_path)) {
        g_clear_pointer(&s->changed_path, g_free);
    }
}
int guard(md_session *s, uint64_t gen) {
    if (!s)
        return MD_REFUSED;
    if (g_cancellable_is_cancelled(s->cancel))
        return MD_CANCELLED;
    for (int i = 0; i < 64 && g_main_context_iteration(s->context, FALSE); ++i)
        if (i == 63)
            return MD_STALE;
    if (g_cancellable_is_cancelled(s->cancel))
        return MD_CANCELLED;
    if (s->lost)
        return MD_STALE;
    if (g_dbus_connection_is_closed(s->bus))
        return MD_UNKNOWN;
    return gen && gen != s->generation ? MD_STALE : MD_OK;
}
void md_cancel(md_session *s) {
    if (s) {
        g_cancellable_cancel(s->cancel);
        g_main_context_wakeup(s->context);
    }
}
void md_close(md_session *s) {
    if (!s)
        return;
    if (s->owner_watch)
        g_dbus_connection_signal_unsubscribe(s->bus, s->owner_watch);
    if (s->subscription)
        g_dbus_connection_signal_unsubscribe(s->bus, s->subscription);
    if (s->bus)
        g_dbus_connection_close_sync(s->bus, NULL, NULL);
    while (g_main_context_iteration(s->context, FALSE)) {
    }
    g_clear_object(&s->bus);
    g_object_unref(s->cancel);
    g_main_context_unref(s->context);
    x_close(s->x);
    g_clear_pointer(&s->graph, free_graph);
    g_clear_pointer(&s->paths, free_plan);
    g_clear_pointer(&s->edges, g_hash_table_unref);
    g_free(s->changed_path);
    g_free(s->parent);
    g_free(s->parent_title);
    g_free(s->toggle_path);
    g_free(s->dialog_path);
    g_free(s->focus_path);
    g_free(s->window);
    g_free(s->title);
    g_free(s->owner);
    g_free(s);
}
int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    if (!out)
        return MD_REFUSED;
    *out = NULL;
    if (pid <= 0 || !valid(title) || !*title || (flags & ~MD_ALLOW_FOREGROUND))
        return MD_REFUSED;
    md_session *s = g_new0(md_session, 1);
    s->cancel = g_cancellable_new();
    s->context = g_main_context_new();
    s->flags = flags;
    s->title = g_strdup(title);
    s->generation = 1;
    s->deadline = g_get_monotonic_time() + 5 * G_TIME_SPAN_SECOND;
    g_main_context_push_thread_default(s->context);
    s->bus = open_bus();
    int r = s->bus ? locate_app(s, pid) : MD_UNSUPPORTED;
    if (r == MD_OK) {
        s->owner_watch = g_dbus_connection_signal_subscribe(
            s->bus, BUS, BUS, "NameOwnerChanged", "/org/freedesktop/DBus", s->owner,
            G_DBUS_SIGNAL_FLAGS_NONE, event, s, NULL);
        s->subscription = g_dbus_connection_signal_subscribe(
            s->bus, s->owner, NULL, NULL, NULL, NULL, G_DBUS_SIGNAL_FLAGS_NONE, event, s, NULL);
        const char *events[] = {"Object", "Window"};
        for (size_t i = 0; i < G_N_ELEMENTS(events); i++) {
            g_autoptr(GVariant) reply =
                call(s, REG, "/org/a11y/atspi/registry", REG, "RegisterEvent",
                     g_variant_new("(sass)", events[i], NULL, s->owner), "()");
            if (!reply) {
                r = MD_UNSUPPORTED;
                break;
            }
        }
    }
    if (r == MD_OK)
        r = top(s, BIND, FALSE, NULL);
    g_main_context_pop_thread_default(s->context);
    if (r != MD_OK) {
        md_close(s);
        return r;
    }
    s->x = x_bind(pid, title);
    s->transitions = !g_strcmp0(g_getenv("MD_LINUX_TRANSITIONS"), "1");
    s->pipeline = !g_strcmp0(g_getenv("MD_LINUX_PIPELINE"), "1");
    s->role_hints = !g_strcmp0(g_getenv("MD_LINUX_ROLE_HINTS"), "1");
    // Back-to-back semantic presses can also race a later label allocation
    // without X11. Extend the same observation hint only by explicit opt-in.
    s->track_layout = (s->x || (s->pipeline && s->role_hints)) &&
                      !g_strcmp0(g_getenv("MD_LINUX_LAYOUT"), "1");
    gboolean graph = !g_strcmp0(g_getenv("MD_LINUX_GRAPH"), "1");
    if (graph || !g_strcmp0(g_getenv("MD_LINUX_DELTA"), "1")) {
        g_autoptr(GVariant) toolkit =
            property(s, ROOT, SPI "Application", "ToolkitName", G_VARIANT_TYPE_STRING);
        if (toolkit && !g_ascii_strcasecmp(g_variant_get_string(toolkit, NULL), "gtk")) {
            s->edges = g_hash_table_new_full(g_str_hash, g_str_equal, g_free,
                                             (GDestroyNotify)g_variant_unref);
            s->transitions = TRUE;
            if (graph)
                s->graph = new_graph();
        }
    }
    *out = s;
    return MD_OK;
}
static gboolean expire(gpointer data) {
    *(gboolean *)data = TRUE;
    return G_SOURCE_REMOVE;
}
int32_t md_wait(md_session *s, uint64_t after, uint32_t ms, uint64_t *generation) {
    if (!s || !generation)
        return MD_REFUSED;
    gboolean expired = FALSE;
    g_autoptr(GSource) timeout = g_timeout_source_new(ms);
    g_source_set_callback(timeout, expire, &expired, NULL);
    g_source_attach(timeout, s->context);
    int r;
    while ((r = guard(s, 0)) == MD_OK) {
        *generation = s->generation;
        if (s->generation > after)
            break;
        if (!ms || expired) {
            r = MD_TIMEOUT;
            break;
        }
        g_main_context_iteration(s->context, TRUE);
    }
    g_source_destroy(timeout);
    return r;
}

static const char *kind(guint32 role) {
    switch (role) {
    case ATSPI_ROLE_TOGGLE_BUTTON:
        return "togglebutton";
    case ATSPI_ROLE_PUSH_BUTTON:
        return "button";
    case ATSPI_ROLE_LABEL:
        return "label";
    case ATSPI_ROLE_PARAGRAPH:
        return "paragraph";
    case ATSPI_ROLE_TEXT:
    case ATSPI_ROLE_ENTRY:
        return "textbox";
    case ATSPI_ROLE_CHECK_BOX:
        return "checkbox";
    case ATSPI_ROLE_LINK:
        return "link";
    case ATSPI_ROLE_PANEL:
        return "panel";
    case ATSPI_ROLE_LIST:
        return "list";
    case ATSPI_ROLE_MENU_ITEM:
        return "menuitem";
    case ATSPI_ROLE_COMBO_BOX:
        return "combobox";
    case ATSPI_ROLE_SLIDER:
        return "slider";
    default:
        return "other";
    }
}
typedef struct {
    const char *role, *name;
    gboolean focused;
    gboolean observe_focus, modal, outside_focus, invalidated;
    uint64_t observed;
    char *dialog;
    guint remaining, bytes;
    JsonBuilder *tree;
    char *hit;
    guint64 state;
    gboolean pending_label;
    uint64_t tree_generation;
    Batch *plan;
    PathPlan *visited;
    GHashTable *items;
    GHashTable *seen, *changes;
    const char *parents[49];
    gboolean repair[49];
    Vertex *predicted;
    gboolean ambiguous;
} Query;

static const char *toggle_value(guint64 state) {
    if (HAS(state, INDETERMINATE))
        return "mixed";
    return HAS(state, CHECKED) ? "checked" : "unchecked";
}

// A label can expose only its accessible name. Keep the common Text path to
// one call. Some bridges report a missing interface as a missing object, so
// require a live answer from that same object before omitting the value.
static int read_text(md_session *s, const char *path, gboolean label_in_tree, char **value) {
    g_autoptr(GError) error = NULL;
    g_autoptr(GVariant) r = call_full(s, s->owner, path, SPI "Text", "GetText",
                                      g_variant_new("(ii)", 0, LIMIT + 1), "(s)", &error);
    if (!r) {
        if (!label_in_tree ||
            !(g_error_matches(error, G_DBUS_ERROR, G_DBUS_ERROR_UNKNOWN_OBJECT) ||
              g_error_matches(error, G_DBUS_ERROR, G_DBUS_ERROR_UNKNOWN_INTERFACE) ||
              g_error_matches(error, G_DBUS_ERROR, G_DBUS_ERROR_UNKNOWN_METHOD)))
            return failure(s);
        g_autoptr(GVariant) reply = call(s, s->owner, path, ACC, "GetInterfaces", NULL, "(as)");
        if (!reply)
            return failure(s);
        g_autoptr(GVariant) interfaces = g_variant_get_child_value(reply, 0);
        g_autofree const char **names = g_variant_get_strv(interfaces, NULL);
        if (!g_strv_contains(names, ACC) || g_strv_contains(names, SPI "Text"))
            return failure(s);
        return MD_OK;
    }
    g_variant_get(r, "(s)", value);
    if (!valid(*value))
        return MD_REFUSED;
    if (**value)
        return MD_OK;

    // Some bridges return empty for an end offset past the document.
    // Bound the exact range and reject a length change during that read.
    g_autoptr(GVariant) count =
        property(s, path, SPI "Text", "CharacterCount", G_VARIANT_TYPE_INT32);
    if (!count)
        return failure(s);
    gint32 n = g_variant_get_int32(count);
    if (n < 0 || n > LIMIT)
        return MD_REFUSED;
    if (!n)
        return MD_OK;
    g_autoptr(GVariant) exact =
        call(s, s->owner, path, SPI "Text", "GetText", g_variant_new("(ii)", 0, n), "(s)");
    if (!exact)
        return failure(s);
    g_clear_pointer(value, g_free);
    g_variant_get(exact, "(s)", value);
    if (!valid(*value) || g_utf8_strlen(*value, -1) != n)
        return MD_REFUSED;
    g_autoptr(GVariant) after =
        property(s, path, SPI "Text", "CharacterCount", G_VARIANT_TYPE_INT32);
    if (!after)
        return failure(s);
    return g_variant_get_int32(after) == n ? MD_OK : MD_STALE;
}
// GTK's bridge marshals role, name, state, parent, index and child count on
// GetItems. Keep that reply for this scan only. The persistent index holds
// solely ordered child references, validated even if a signal went missing.
#define ITEMS "(a((so)(so)(so)iiassusau))"
static GHashTable *snapshot(md_session *s) {
    g_autoptr(GVariant) reply = call(s, s->owner, "/org/a11y/atspi/cache", SPI "Cache",
                                     "GetItems", NULL, ITEMS);
    if (!reply || g_variant_get_size(reply) > 4 * 1024 * 1024)
        return NULL;
    g_autoptr(GVariant) list = g_variant_get_child_value(reply, 0);
    if (g_variant_n_children(list) > 4096)
        return NULL;
    g_autoptr(GHashTable) items = g_hash_table_new_full(
        g_str_hash, g_str_equal, g_free, (GDestroyNotify)g_variant_unref);
    for (gsize i = 0; i < g_variant_n_children(list); i++) {
        g_autoptr(GVariant) row = g_variant_get_child_value(list, i);
        const char *owner, *path;
        g_variant_get_child(row, 0, "(&s&o)", &owner, &path);
        if (strcmp(owner, s->owner) || !valid(path) || g_hash_table_contains(items, path))
            return NULL;
        g_hash_table_insert(items, g_strdup(path), g_steal_pointer(&row));
    }
    return g_hash_table_contains(items, s->window) ? g_steal_pointer(&items) : NULL;
}

static gboolean same_edges(md_session *s, GHashTable *items, const char *parent,
                           GVariant *edges, int count) {
    if (count < 0 || g_variant_n_children(edges) != (gsize)count)
        return FALSE;
    for (int i = 0; i < count; i++) {
        const char *owner, *path, *bus, *up;
        int index;
        g_variant_get_child(edges, i, "(&s&o)", &owner, &path);
        GVariant *child = g_hash_table_lookup(items, path);
        if (!child || strcmp(owner, s->owner))
            return FALSE;
        g_variant_get_child(child, 2, "(&s&o)", &bus, &up);
        g_variant_get_child(child, 3, "i", &index);
        if (index != i || strcmp(bus, s->owner) || strcmp(up, parent))
            return FALSE;
    }
    return TRUE;
}

static GVariant *branch(md_session *s, GHashTable *items, const char *path) {
    GVariant *row = g_hash_table_lookup(items, path);
    int count = -1;
    if (row)
        g_variant_get_child(row, 4, "i", &count);
    GVariant *edges = g_hash_table_lookup(s->edges, path);
    if (edges && same_edges(s, items, path, edges, count))
        return g_variant_ref(edges);
    if (edges) {
        // A previously validated branch changed without a notification.
        // Retire pending input even if the replacement has the same name.
        ++s->generation;
        g_hash_table_remove(s->edges, path);
    }
    if (!count)
        return g_variant_ref_sink(g_variant_new_array(G_VARIANT_TYPE("(so)"), NULL, 0));
    // Unknown counts, incomplete snapshots and changed branches require a
    // direct enumeration. Retain at most 256 lists of 8 KiB each.
    GVariant *live = children(s, s->owner, path);
    if (live && strlen(path) <= 1024 && g_variant_get_size(live) <= 8192 &&
        same_edges(s, items, path, live, count)) {
        if (g_hash_table_size(s->edges) >= 256)
            g_hash_table_remove_all(s->edges);
        g_hash_table_insert(s->edges, g_strdup(path), g_variant_ref(live));
    }
    return live;
}

static int metadata(GVariant *row, guint32 *role, guint64 *state, char **name) {
    g_variant_get_child(row, 7, "u", role);
    g_autoptr(GVariant) words = g_variant_get_child_value(row, 9);
    int r = decode_state(words, state);
    if (r != MD_OK)
        return r;
    if (*role == ATSPI_ROLE_PASSWORD_TEXT)
        *name = g_strdup("");
    else
        g_variant_get_child(row, 6, "s", name);
    return valid(*name) ? MD_OK : MD_REFUSED;
}

// Some document bridges omit SENSITIVE on editable paragraphs. This
// read-only predicate never grants SetTextContents or InsertText.
static gboolean focused_paragraph(guint64 state) {
    return HAS(state, FOCUSED) && HAS(state, EDITABLE) && HAS(state, ENABLED) &&
           HAS(state, FOCUSABLE) && !HAS(state, READ_ONLY);
}

// GTK reports modality on collapsed popovers. Require a toggle's empty
// leaf, GTK's unmapped sentinel and only modality, sensitivity and enablement.
// Never apply this classification to top-level objects or cached metadata.
static gboolean collapsed_popover(md_session *s, Node *node, guint32 role,
                                   guint64 state, const char *name) {
    if (!HAS(state, MODAL) || role != ATSPI_ROLE_PANEL || !name || *name ||
        (state != (HAS(state, MODAL) | HAS(state, SENSITIVE) | HAS(state, ENABLED))) ||
        !node->children.reply)
        return FALSE;
    g_autoptr(GVariant) children = g_variant_get_child_value(node->children.reply, 0);
    if (g_variant_n_children(children))
        return FALSE;
    // GTK enumerates these under the frame but reports the owning toggle
    // through Accessible.Parent.
    g_autoptr(GVariant) parent = property(s, node->path, ACC, "Parent", G_VARIANT_TYPE("(so)"));
    if (!parent)
        return FALSE;
    const char *owner, *path;
    g_variant_get(parent, "(&s&o)", &owner, &path);
    if (strcmp(owner, s->owner))
        return FALSE;
    g_autoptr(GVariant) type = call(s, owner, path, ACC, "GetRole", NULL, "(u)");
    guint32 id;
    if (!type)
        return FALSE;
    g_variant_get(type, "(u)", &id);
    if (id != ATSPI_ROLE_TOGGLE_BUTTON)
        return FALSE;
    g_autoptr(GVariant) reply = call(s, owner, path, ACC, "GetState", NULL, "(au)");
    if (!reply)
        return FALSE;
    g_autoptr(GVariant) words = g_variant_get_child_value(reply, 0);
    guint64 toggle;
    if (decode_state(words, &toggle) != MD_OK || HAS(toggle, CHECKED) || HAS(toggle, EXPANDED) ||
        HAS(toggle, PRESSED) || HAS(toggle, MODAL) || HAS(toggle, INDETERMINATE))
        return FALSE;
    g_autoptr(GVariant) attrs = call(s, s->owner, node->path, ACC, "GetAttributes", NULL, "(a{ss})");
    if (!attrs)
        return FALSE;
    g_autoptr(GVariant) dict = g_variant_get_child_value(attrs, 0);
    const char *toolkit;
    if (!g_variant_lookup(dict, "toolkit", "&s", &toolkit) || strcmp(toolkit, "gtk"))
        return FALSE;
    g_autoptr(GVariant) bounds = call(s, s->owner, node->path, SPI "Component", "GetExtents",
                                      g_variant_new("(u)", ATSPI_COORD_TYPE_SCREEN), "((iiii))");
    if (!bounds)
        return FALSE;
    gint x, y, w, h;
    g_variant_get(bounds, "((iiii))", &x, &y, &w, &h);
    return x == G_MININT && y == G_MININT && w == 1 && h == 1;
}

static int observe_vertex(md_session *s, Query *q, int depth, guint slot, const char *path,
                          guint32 role, guint64 state, const char *name, gboolean *repair) {
    if (strlen(path) > 1024 || !strcmp(path, s->window) ||
        !g_hash_table_add(q->seen, g_strdup(path)))
        return MD_REFUSED;
    Vertex *old = g_hash_table_lookup(s->graph->nodes, path);
    const char *parent = q->parents[depth];
    gboolean moved = !old || old->slot != slot || strcmp(old->parent, parent);
    *repair = q->repair[depth] || moved || old->subtree;
    g_autofree char *key = NULL;
    if (role != ATSPI_ROLE_PASSWORD_TEXT && HAS(state, VISIBLE) && HAS(state, SHOWING)) {
        if (name)
            key = selector_key(kind(role), name);
        else if (old && old->role == role && !old->dirty && !*repair)
            return MD_OK; // No name requested for this freshly excluded role.
    }
    if (!*repair && !old->dirty && old->role == role && !g_strcmp0(old->selector, key))
        return MD_OK;
    Vertex *v = g_new0(Vertex, 1);
    v->path = g_strdup(path);
    v->parent = g_strdup(parent);
    v->slot = slot;
    v->role = role;
    v->selector = g_steal_pointer(&key);
    g_hash_table_insert(q->changes, v->path, v);
    return MD_OK;
}

// Only observation may cross a web dialog boundary. Keep scanning siblings
// to reject ambiguous focus and additional modals, but expose only the dialog.
static int walk(md_session *s, Query *q, GVariant *list, int depth, guint32 parent,
                gboolean web, gboolean inside) {
    if (depth > 48)
        return MD_REFUSED;

    if (!list)
        return failure(s);
    if (g_variant_n_children(list) > q->remaining)
        return MD_REFUSED;
    q->remaining -= g_variant_n_children(list);
    GVariantIter it;
    g_variant_iter_init(&it, list);
    g_auto(Batch) batch = {0};
    guint slot = 0;
    for (;;) {
        Node *node;
        GVariant *row = NULL;
        Node item = {0};
        if (q->items) {
            const char *owner;
            if (!g_variant_iter_next(&it, "(&s&o)", &owner, &item.path))
                break;
            if (strcmp(owner, s->owner))
                return MD_REFUSED;
            row = g_hash_table_lookup(q->items, item.path);
            node = &item;
            if (!row) {
                if (batch.index == batch.count) {
                    clear_batch(&batch);
                    // Pipeline only siblings already enumerated in this
                    // window. Never speculate into a detached subtree.
                    GVariantIter next = it;
                    const char *candidate = item.path;
                    do {
                        if (strcmp(owner, s->owner))
                            return MD_REFUSED;
                        if (g_hash_table_contains(q->items, candidate))
                            continue;
                        Node *n = &batch.nodes[batch.count++];
                        n->path = candidate;
                        if (s->graph && depth && !q->tree && !q->focused &&
                            (!q->predicted || strcmp(q->predicted->path, candidate)))
                            n->deferred_role = q->role;
                    } while (s->graph && batch.count < BATCH_SIZE &&
                             g_variant_iter_next(&next, "(&s&o)", &owner, &candidate));
                    int status = submit(s, &batch, TRUE, NULL);
                    if (status != MD_OK)
                        return status;
                }
                node = &batch.nodes[batch.index++];
            }
        } else if (q->plan) {
            const char *owner, *path;
            if (!g_variant_iter_next(&it, "(&s&o)", &owner, &path))
                break;
            if (strcmp(owner, s->owner))
                return MD_REFUSED;
            if (q->plan->index == q->plan->count)
                return MD_STALE;
            node = &q->plan->nodes[q->plan->index++];
            if (strcmp(path, node->path) || s->paths->depth[q->plan->index - 1] != (guint)depth)
                return MD_STALE;
        } else {
            if (batch.index == batch.count) {
                // Sparse text predicates only need names for live text roles.
                const char *defer = s->transitions && !q->tree && !q->focused &&
                                    !strcmp(q->role, "textbox") ? q->role : NULL;
                int status = fetch(s, &batch, &it, TRUE, defer);
                if (status == MD_UNMET)
                    break;
                if (status != MD_OK)
                    return status;
            }
            node = &batch.nodes[batch.index++];
        }
        // Batch completion drains the event context. Discard invalidated
        // observations before requesting any further descendants or text.
        if (q->tree_generation && q->tree_generation != s->generation)
            return MD_STALE;
        // Opening or closing a web dialog can destroy a whole batch of
        // objects before their metadata arrives. Discard the entire read.
        if (web && q->observe_focus && q->observed != s->generation) {
            q->invalidated = TRUE;
            return MD_STALE;
        }
        const char *path = node->path;
        if (q->visited) {
            if (q->visited->count == BATCH_SIZE - 1 || strlen(path) > LIMIT) {
                q->visited = NULL;
            } else {
                guint i = q->visited->count++;
                q->visited->paths[i] = g_strdup(path);
                q->visited->depth[i] = depth;
            }
        }
        guint32 id;
        guint64 state;
        g_autofree char *name = NULL;
        int r = row ? metadata(row, &id, &state, &name)
                    : inspect(s, node, &id, &state, &name);
        if (r != MD_OK)
            return r;
        gboolean repair = FALSE;
        if (s->graph) {
            r = observe_vertex(s, q, depth, slot++, path, id, state, name, &repair);
            if (r != MD_OK)
                return r;
        }
        gboolean dialog = FALSE;
        if (HAS(state, MODAL) && (!s->parent || HAS(state, SHOWING) || HAS(state, VISIBLE)) &&
            (row || depth || !collapsed_popover(s, node, id, state, name))) {
            if (s->parent || row || parent != ATSPI_ROLE_DOCUMENT_WEB ||
                id != ATSPI_ROLE_DIALOG || !HAS(state, VISIBLE) || !HAS(state, SHOWING) ||
                !HAS(state, ENABLED) || !HAS(state, SENSITIVE) || !(s->flags & MD_ALLOW_FOREGROUND) ||
                !(q->tree || q->observe_focus) || q->modal || q->outside_focus)
                return MD_REFUSED;
            dialog = q->modal = TRUE;
            s->web_modal = TRUE;
            if (q->tree) {
                json_builder_reset(q->tree);
                json_builder_begin_array(q->tree);
            } else {
                q->dialog = g_strdup(path);
            }
        }
        if (!inside && HAS(state, FOCUSED)) {
            q->outside_focus = TRUE;
            if (q->modal)
                return MD_REFUSED;
        }
        const char *role = kind(id);
        if (q->visited && s->role_hints)
            q->visited->roles[q->visited->count - 1] = role;
        if (id == ATSPI_ROLE_PASSWORD_TEXT || !HAS(state, VISIBLE) || !HAS(state, SHOWING))
            continue;
        if (q->tree && (!q->modal || dialog || inside)) {
            if (id == ATSPI_ROLE_LABEL && !g_strcmp0(path, s->changed_path))
                q->pending_label = TRUE;
            g_autofree char *value = NULL;
            if (!strcmp(role, "textbox") || !strcmp(role, "label") ||
                (id == ATSPI_ROLE_PARAGRAPH && focused_paragraph(state))) {
                r = read_text(s, path, id == ATSPI_ROLE_LABEL, &value);
                if (r != MD_OK)
                    return r;
            }
            if (id == ATSPI_ROLE_TOGGLE_BUTTON)
                value = g_strdup(toggle_value(state));
            q->bytes += strlen(name) + (value ? strlen(value) : 0);
            if (q->bytes > 1024 * 1024)
                return MD_REFUSED;
            json_builder_begin_object(q->tree);
            json_builder_set_member_name(q->tree, "role");
            json_builder_add_string_value(q->tree, role);
            json_builder_set_member_name(q->tree, "name");
            json_builder_add_string_value(q->tree, name);
            if (value) {
                json_builder_set_member_name(q->tree, "value");
                json_builder_add_string_value(q->tree, value);
            }
            json_builder_end_object(q->tree);
        } else if (!q->tree && !strcmp(role, q->role) &&
                   (q->focused ? HAS(state, FOCUSED) != 0 : !strcmp(name, q->name))) {
            if (q->hit)
                return MD_REFUSED;
            if (q->focused && q->name && strcmp(name, q->name))
                return MD_REFUSED;
            q->hit = g_strdup(path);
            q->state = state;
        }
        if (!row && !node->children.reply)
            return failure(s);
        if (s->graph) {
            if (repair)
                g_hash_table_remove(s->edges, path);
            if (depth < 48) {
                q->parents[depth + 1] = path;
                q->repair[depth + 1] = repair;
            }
        }
        g_autoptr(GVariant) nested = row ? branch(s, q->items, path)
                                         : g_variant_get_child_value(node->children.reply, 0);
        r = walk(s, q, nested, depth + 1, id, web || id == ATSPI_ROLE_DOCUMENT_WEB,
                 inside || dialog);
        if (r != MD_OK)
            return r;
    }
    return MD_OK;
}
int begin_read(md_session *s, uint64_t gen, gboolean foreground) {
    int r = guard(s, gen);
    if (r != MD_OK)
        return r;
    if (foreground && !(s->flags & MD_ALLOW_FOREGROUND))
        return MD_REFUSED;
    s->deadline = g_get_monotonic_time() + 5 * G_TIME_SPAN_SECOND;
    return top(s, CURRENT, foreground, NULL);
}
// Borrow a small previous traversal only to schedule requests. Rebuild the
// traversal from fresh replies and check every edge before using a result.
// No speculative text or action requests. A changed traversal retires the
// plan and invalidates this observation, including when events arrive late.
static int traverse(md_session *s, Query *q) {
    q->remaining = 2048;
    // A chooser's full tree is usually read once while its contents load.
    // Avoid building an application index for that transient observation.
    if (s->edges && !(s->parent && q->tree)) {
        g_autoptr(GHashTable) items = snapshot(s);
        if (items) {
            g_autoptr(GVariant) roots = branch(s, items, s->window);
            q->items = items;
            int r = walk(s, q, roots, 0, 0, FALSE, FALSE);
            q->items = NULL;
            return r;
        }
        g_hash_table_remove_all(s->edges);
    }
    if (s->paths) {
        g_auto(Batch) batch = {0};
        batch.count = s->paths->count;
        gboolean defer = s->role_hints && !q->tree && !q->focused &&
                         (!strcmp(q->role, "button") || !strcmp(q->role, "label"));
        for (guint i = 0; i < batch.count; ++i) {
            batch.nodes[i].path = s->paths->paths[i];
            if (defer && strcmp(q->role, s->paths->roles[i]))
                batch.nodes[i].deferred_role = q->role;
        }
        g_autoptr(GVariant) list = NULL;
        int r = enumerate(s, &batch, TRUE, &list);
        if (r != MD_OK)
            return r;
        q->plan = &batch;
        r = walk(s, q, list, 0, 0, FALSE, FALSE);
        q->plan = NULL;
        if (r == MD_OK && batch.index != batch.count)
            r = MD_STALE;
        if (r != MD_OK) {
            g_clear_pointer(&s->paths, free_plan);
            if (r == MD_STALE)
                ++s->generation;
        }
        return r;
    }
    g_autoptr(PathPlan) paths = s->pipeline ? g_new0(PathPlan, 1) : NULL;
    q->visited = paths;
    g_autoptr(GVariant) list = children(s, s->owner, s->window);
    int r = walk(s, q, list, 0, 0, FALSE, FALSE);
    if (r == MD_OK && q->visited && paths->count)
        s->paths = g_steal_pointer(&paths);
    q->visited = NULL;
    return r;
}

// GTK implements canonical Collection matching by traversing the current
// accessible children, including those absent from Cache.GetItems. Ask
// for every visible candidate, including newly renamed siblings. A separate
// traversal looks for unsafe states regardless of visibility or role.
static GVariant *collection(md_session *s, gboolean candidates) {
    guint64 mask = candidates ? HAS(UINT64_MAX, VISIBLE) | HAS(UINT64_MAX, SHOWING)
                              : HAS(UINT64_MAX, MODAL) | HAS(UINT64_MAX, DEFUNCT) |
                                HAS(UINT64_MAX, STALE);
    gint32 states[] = {(gint32)mask, (gint32)(mask >> 32)};
    gint32 roles[4] = {0};
    if (candidates) {
        if (s->parent)
            roles[ATSPI_ROLE_PUSH_BUTTON / 32] = 1u << (ATSPI_ROLE_PUSH_BUTTON % 32);
        else {
            roles[ATSPI_ROLE_TEXT / 32] |= 1u << (ATSPI_ROLE_TEXT % 32);
            roles[ATSPI_ROLE_ENTRY / 32] |= 1u << (ATSPI_ROLE_ENTRY % 32);
        }
    }
    GVariant *params = g_variant_new("((@aiia{ss}i@aiiasib)uib)",
        g_variant_new_fixed_array(G_VARIANT_TYPE_INT32, states, 2, sizeof(gint32)),
        candidates ? ATSPI_Collection_MATCH_ALL : ATSPI_Collection_MATCH_ANY,
        NULL, ATSPI_Collection_MATCH_ALL,
        g_variant_new_fixed_array(G_VARIANT_TYPE_INT32, roles, 4, sizeof(gint32)),
        ATSPI_Collection_MATCH_ANY, NULL, ATSPI_Collection_MATCH_ALL, FALSE,
        ATSPI_Collection_SORT_ORDER_CANONICAL, BATCH_SIZE + 1, TRUE);
    g_autoptr(GVariant) reply = call(s, s->owner, s->window, SPI "Collection", "GetMatches",
                                     params, "(a(so))");
    return reply ? g_variant_get_child_value(reply, 0) : NULL;
}

// Bootstrap a chooser selector from the fresh GTK rows instead of walking
// the file list. These paths are provisional until Collection, live edges,
// metadata and the final target check all agree.
static Vertex *seed_chooser(md_session *s, Query *q) {
    g_autoptr(GHashTable) items = snapshot(s);
    if (!items)
        return NULL;
    const char *path = NULL;
    GHashTableIter it;
    gpointer key, row;
    g_hash_table_iter_init(&it, items);
    while (g_hash_table_iter_next(&it, &key, &row)) {
        guint32 role;
        g_variant_get_child(row, 7, "u", &role);
        if (role != ATSPI_ROLE_PUSH_BUTTON)
            continue;
        const char *name;
        g_variant_get_child(row, 6, "&s", &name);
        if (!strcmp(name, q->name)) {
            if (path)
                return NULL;
            path = key;
        }
    }
    Vertex *target = NULL;
    while (path && strcmp(path, s->window)) {
        row = g_hash_table_lookup(items, path);
        if (!row || strlen(path) > 1024 || g_hash_table_size(q->changes) >= 49 ||
            !g_hash_table_add(q->seen, g_strdup(path)))
            return NULL;
        const char *owner, *parent;
        gint32 slot;
        g_variant_get_child(row, 2, "(&s&o)", &owner, &parent);
        g_variant_get_child(row, 3, "i", &slot);
        if (slot < 0 || strcmp(owner, s->owner) || strlen(parent) > 1024)
            return NULL;
        Vertex *v = g_new0(Vertex, 1);
        v->path = g_strdup(path);
        v->parent = g_strdup(parent);
        v->slot = slot;
        g_variant_get_child(row, 7, "u", &v->role);
        if (!target) {
            v->selector = selector_key(q->role, q->name);
            target = v;
        }
        g_hash_table_insert(q->changes, v->path, v);
        path = parent;
    }
    return target;
}

// Return FALSE to repair with the ordinary traversal. No action, text or
// cached positive result is used in this path. Recheck each ancestor
// through live child lists, not a parent pointer from a detached widget.
static gboolean indexed_hit(md_session *s, Query *q) {
    if (!q->predicted || strcmp(q->role, s->parent ? "button" : "textbox"))
        return FALSE;
    g_autoptr(GVariant) candidates = collection(s, TRUE);
    if (!candidates || !g_variant_n_children(candidates) ||
        g_variant_n_children(candidates) > BATCH_SIZE)
        return FALSE;
    GVariantIter it;
    g_variant_iter_init(&it, candidates);
    g_auto(Batch) batch = {0};
    if (fetch(s, &batch, &it, FALSE, NULL) != MD_OK)
        return FALSE;
    const char *found = NULL;
    guint64 state = 0;
    for (guint i = 0; i < batch.count; ++i) {
        Node *n = &batch.nodes[i];
        guint32 role;
        guint64 bits;
        g_autofree char *name = NULL;
        if (inspect(s, n, &role, &bits, &name) != MD_OK ||
            strcmp(kind(role), q->role) || HAS(bits, MODAL) ||
            !HAS(bits, VISIBLE) || !HAS(bits, SHOWING))
            return FALSE;
        if (!strcmp(name, q->name)) {
            if (found) {
                q->ambiguous = TRUE;
                return FALSE;
            }
            found = n->path;
            state = bits;
        }
    }
    if (!found || strcmp(found, q->predicted->path) ||
        strcmp(kind(q->predicted->role), q->role))
        return FALSE;
    Vertex *chain[49];
    guint depth = 0;
    Vertex *v = q->predicted;
    for (;;) {
        if (!v || v->subtree || depth == G_N_ELEMENTS(chain))
            return FALSE;
        chain[depth++] = v;
        if (!strcmp(v->parent, s->window))
            break;
        v = g_hash_table_lookup(g_hash_table_size(q->changes) ? q->changes : s->graph->nodes,
                                v->parent);
    }
    while (depth) {
        v = chain[--depth];
        g_autoptr(GVariant) list = children(s, s->owner, v->parent);
        if (!list || v->slot >= g_variant_n_children(list))
            return FALSE;
        const char *owner, *path;
        g_variant_get_child(list, v->slot, "(&s&o)", &owner, &path);
        if (strcmp(owner, s->owner) || strcmp(path, v->path))
            return FALSE;
        if (!depth)
            break;
        g_auto(Batch) parent = {.count = 1};
        parent.nodes[0].path = v->path;
        guint32 role;
        guint64 bits;
        g_autofree char *name = NULL;
        if (submit(s, &parent, FALSE, NULL) != MD_OK ||
            inspect(s, &parent.nodes[0], &role, &bits, &name) != MD_OK ||
            role != v->role || role == ATSPI_ROLE_PASSWORD_TEXT ||
            HAS(bits, MODAL) || !HAS(bits, VISIBLE) || !HAS(bits, SHOWING))
            return FALSE;
    }
    g_autoptr(GVariant) unsafe = collection(s, FALSE);
    if (!unsafe || g_variant_n_children(unsafe) > BATCH_SIZE)
        return FALSE;
    if (g_variant_n_children(unsafe)) {
        // The chooser contains collapsed modal panels. As in walk(),
        // only a panel with neither visibility bit can be ignored.
        g_variant_iter_init(&it, unsafe);
        if (!s->parent)
            return FALSE;
        batch.exhausted = FALSE;
        if (fetch(s, &batch, &it, FALSE, NULL) != MD_OK)
            return FALSE;
        for (guint i = 0; i < batch.count; ++i) {
            guint32 role;
            guint64 bits;
            g_autofree char *name = NULL;
            if (inspect(s, &batch.nodes[i], &role, &bits, &name) != MD_OK ||
                role != ATSPI_ROLE_PANEL || !HAS(bits, MODAL) ||
                HAS(bits, VISIBLE) || HAS(bits, SHOWING))
                return FALSE;
        }
    }
    q->remaining = 2048;
    q->hit = g_strdup(q->predicted->path);
    q->state = state;
    return TRUE;
}

static int scan(md_session *s, Query *q) {
    WindowGraph *g = s->graph;
    if (!g)
        return traverse(s, q);
    g_autoptr(GHashTable) changes = vertices();
    g_autoptr(GHashTable) seen = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL);
    q->changes = changes;
    q->seen = seen;
    q->parents[0] = s->window;
    q->repair[0] = g->reset;
    q->predicted = NULL;
    q->ambiguous = FALSE;
    // Reconcile peripheral branches too, even without a single signal.
    if (!g->reset && g->hits < 16 && q->name && !q->focused) {
        g_autofree char *key = selector_key(q->role, q->name);
        GPtrArray *matches = g_hash_table_lookup(g->selectors, key);
        if (matches && matches->len == 1) {
            Vertex *v = g_ptr_array_index(matches, 0);
            if (!v->dirty)
                q->predicted = v;
        }
    }
    uint64_t generation = s->generation;
    gboolean seed = s->parent && !q->tree && !q->focused && q->name &&
                    !strcmp(q->role, "button") && !g_hash_table_size(g->nodes);
    if (seed)
        q->predicted = seed_chooser(s, q);
    if (indexed_hit(s, q)) {
        if (seed)
            reconcile(s, seen, changes);
        ++g->hits;
        q->changes = q->seen = NULL;
        q->predicted = NULL;
        return MD_OK;
    }
    if (seed) {
        q->predicted = NULL;
        g_hash_table_remove_all(seen);
        g_hash_table_remove_all(changes);
    }
    int r = q->ambiguous ? MD_REFUSED : traverse(s, q);
    gboolean replaced = q->predicted && q->hit && strcmp(q->predicted->path, q->hit);
    if (r == MD_OK) {
        reconcile(s, seen, changes);
        if (replaced) {
            if (generation == s->generation)
                ++s->generation;
            r = MD_STALE;
        }
    } else if (generation == s->generation)
        ++s->generation;
    q->changes = q->seen = NULL;
    q->predicted = NULL;
    return r;
}

int32_t md_tree(md_session *s, char *out, uint32_t capacity, uint32_t *used) {
    if (!used)
        return MD_REFUSED;
    *used = 0;
    // During a layout animation, each new allocation invalidates a full
    // traversal. Skip that traversal on notification. A timeout only
    // permits a fresh scan and never establishes a successful predicate.
    if (s && s->burst_at) {
        gint64 left = s->burst_at + 40000 - g_get_monotonic_time();
        if (left > 0) {
            uint64_t observed;
            int r = md_wait(s, s->generation, (left + 999) / 1000, &observed);
            if (r != MD_TIMEOUT)
                return r == MD_OK ? MD_STALE : r;
        }
        s->burst_at = 0;
    }
    int r = begin_read(s, 0, FALSE);
    if (r != MD_OK)
        return r;
    g_autoptr(JsonBuilder) b = json_builder_new();
    uint64_t generation = s->generation;
    Query q = {.tree = b, .tree_generation = s->transitions ? generation : 0};
    json_builder_begin_array(b);
    r = scan(s, &q);
    if (r != MD_OK)
        return r;
    s->web_modal = q.modal;
    s->focus_generation = 0;
    // A visible label can publish text before its size allocation. Spend
    // only the remainder of the observation budget on a pending event.
    // Never replace the caller's generation, even on identical bounds.
    if (q.pending_label && s->changed_path && generation == s->generation) {
        gint64 left = MIN(s->deadline, s->changed_at + 25000) - g_get_monotonic_time();
        g_clear_pointer(&s->changed_path, g_free);
        if (left > 0) {
            uint64_t observed;
            r = md_wait(s, generation, (left + 999) / 1000, &observed);
            if (r == MD_OK)
                return MD_STALE;
            if (r != MD_TIMEOUT)
                return r;
        }
    }
    json_builder_end_array(b);
    g_autoptr(JsonNode) root = json_builder_get_root(b);
    g_autofree char *json = json_to_string(root, FALSE);
    r = guard(s, 0);
    if (r != MD_OK)
        return r;
    *used = strlen(json);
    if (!out || capacity < *used)
        return MD_UNMET;
    memcpy(out, json, *used);
    return MD_OK;
}
static int resolve(md_session *s, Query *q) {
    int r = scan(s, q);
    if (s->edges && r == MD_OK && q->hit) {
        // The snapshot establishes uniqueness. Re-read the exact object
        // before accepting the predicate or considering a dispatch.
        g_auto(Batch) batch = {.count = 1};
        Node *node = &batch.nodes[0];
        node->path = q->hit;
        r = submit(s, &batch, FALSE, NULL);
        guint32 id;
        g_autofree char *name = NULL;
        if (r == MD_OK)
            r = inspect(s, node, &id, &q->state, &name);
        if (r == MD_OK && (id == ATSPI_ROLE_PASSWORD_TEXT || HAS(q->state, MODAL) ||
                           !HAS(q->state, VISIBLE) || !HAS(q->state, SHOWING) ||
                           strcmp(kind(id), q->role) || (q->name && strcmp(name, q->name)) ||
                           (q->focused && !HAS(q->state, FOCUSED))))
            r = MD_STALE;
    }
    if (r != MD_OK)
        g_clear_pointer(&q->hit, g_free);
    return r == MD_OK && !q->hit ? MD_UNMET : r;
}
// Compare an exact button rendering to a previously observed clean frame.
// This is a visual predicate only. It cannot certify persistence.
static int button_pixels(md_session *s, const char *path, const char *expected) {
    g_autoptr(GVariant) bounds = call(s, s->owner, path, SPI "Component", "GetExtents",
                                      g_variant_new("(u)", ATSPI_COORD_TYPE_WINDOW), "((iiii))");
    if (!bounds)
        return failure(s);
    gint x, y, w, h;
    g_variant_get(bounds, "((iiii))", &x, &y, &w, &h);
    if (x < 0 || y < 0 || w <= 0 || h <= 0)
        return MD_REFUSED;
    return x_pixels(s, x, y, w, h, expected);
}

// The worker checks a positive selector, then a negative effect before
// sending a foreground key. Preserve the positive dependency across that
// second probe. Never use this record to grant foreground access.
static void key_dependency(md_session *s, Query *q, const char *path, const char *value) {
    WindowGraph *g = s->graph;
    if (!g || q->focused || (strcmp(q->role, "textbox") && strcmp(q->role, "button")))
        return;
    g_free(g->key_role);
    g_free(g->key_name);
    g_free(g->key_path);
    g_free(g->key_value);
    g->key_role = g_strdup(q->role);
    g->key_name = g_strdup(q->name);
    g->key_path = g_strdup(path);
    g->key_value = value ? g_compute_checksum_for_string(G_CHECKSUM_SHA256, value, -1) : NULL;
    g->key_generation = q->observed;
}

static int validate_key(md_session *s, uint64_t generation) {
    WindowGraph *g = s->graph;
    if (g->key_generation != generation)
        return s->parent ? MD_REFUSED : MD_OK;
    Query q = {.role = g->key_role, .name = g->key_name};
    int r = resolve(s, &q);
    g_autofree char *path = q.hit;
    if (r != MD_OK)
        return r == MD_UNMET ? MD_STALE : r;
    if (strcmp(path, g->key_path) || !HAS(q.state, ENABLED) || !HAS(q.state, SENSITIVE))
        return MD_STALE;
    if (g->key_value) {
        g_autofree char *value = NULL;
        r = read_text(s, path, FALSE, &value);
        if (r != MD_OK)
            return r;
        g_autofree char *hash = g_compute_checksum_for_string(G_CHECKSUM_SHA256, value, -1);
        if (strcmp(hash, g->key_value))
            return MD_STALE;
    }
    return top(s, CURRENT, TRUE, NULL);
}

int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected) {
    if (!valid(role) || !*role || !valid(name) || (expected && !valid(expected)))
        return MD_REFUSED;
    if (!strcmp(role, "window-title") || !strcmp(role, "active-dialog") ||
        !strcmp(role, "dialog-closed")) {
        int r = guard(s, 0);
        if (r != MD_OK)
            return r;
        if (!*name || expected || !(s->flags & MD_ALLOW_FOREGROUND))
            return MD_REFUSED;
        enum Top mode = !strcmp(role, "window-title") ? TITLE :
                        !strcmp(role, "active-dialog") ? OPENED : CLOSED;
        if (mode == CLOSED && (!s->parent || strcmp(name, s->title)))
            return MD_REFUSED;
        s->deadline = g_get_monotonic_time() + 5 * G_TIME_SPAN_SECOND;
        return top(s, mode, FALSE, name);
    }
    gboolean pixels = !strcmp(role, "button-pixels");
    if (pixels && (!*name || !expected || strlen(expected) != 64 ||
                   strspn(expected, "0123456789abcdef") != 64))
        return MD_REFUSED;
    gboolean paragraph = !strcmp(role, "focused-paragraph");
    gboolean focused = paragraph || !strcmp(role, "focused-textbox");
    if (!strcmp(role, "paragraph") && expected)
        return MD_REFUSED;
    if (focused && !expected)
        return MD_REFUSED;
    int r = begin_read(s, 0, focused || pixels);
    if (r != MD_OK)
        return r;
    gboolean cycle = !strcmp(role, "toggle-cycle");
    const char *target = pixels ? "button" : paragraph ? "paragraph" :
                         focused ? "textbox" : cycle ? "togglebutton" : role;
    Query q = {.role = target, .name = name, .focused = focused,
               .observe_focus = focused && !paragraph, .observed = s->generation};
    r = resolve(s, &q);
    if (q.invalidated) {
        g_free(q.dialog);
        r = top(s, CURRENT, TRUE, NULL);
        if (r != MD_OK)
            return r;
        q = (Query){.role = target, .name = name, .focused = TRUE,
                    .observe_focus = TRUE, .observed = s->generation};
        r = resolve(s, &q);
    }
    g_autofree char *dialog = q.dialog;
    g_autofree char *path = q.hit;
    if (cycle && r == MD_OK)
        return !expected && !g_strcmp0(path, s->toggle_path) && s->toggle_phase == 2 &&
               !HAS(q.state, CHECKED) && !HAS(q.state, INDETERMINATE);
    if (r != MD_OK)
        return r;
    if (!expected) {
        key_dependency(s, &q, path, NULL);
        return MD_OK;
    }
    if (pixels)
        return button_pixels(s, path, expected);
    if (!strcmp(role, "togglebutton"))
        return !strcmp(toggle_value(q.state), expected);
    if (paragraph) {
        if (!focused_paragraph(q.state))
            return MD_REFUSED;
    } else if (focused && (!HAS(q.state, EDITABLE) || !HAS(q.state, ENABLED) || !HAS(q.state, SENSITIVE)))
        return MD_REFUSED;
    if (!paragraph && strcmp(q.role, "textbox") && strcmp(role, "label"))
        return !strcmp(name, expected);
    g_autofree char *actual = NULL;
    r = read_text(s, path, FALSE, &actual);
    if (r != MD_OK)
        return r;
    if (strcmp(actual, expected))
        return MD_UNMET;
    key_dependency(s, &q, path, actual);
    if (q.observe_focus) {
        s->web_modal = q.modal;
        g_free(s->dialog_path);
        g_free(s->focus_path);
        s->dialog_path = g_steal_pointer(&dialog);
        s->focus_path = q.modal ? g_strdup(path) : NULL;
        s->focus_generation = q.observed;
    }
    return MD_OK;
}
static int action(md_session *s, const char *path) {
    g_autoptr(GVariant) r = call(s, s->owner, path, SPI "Action", "GetActions", NULL, "(a(sss))");
    if (!r)
        return failure(s);
    g_autoptr(GVariant) list = g_variant_get_child_value(r, 0);
    if (g_variant_n_children(list) != 1)
        return MD_REFUSED;
    g_autoptr(GVariant) id =
        call(s, s->owner, path, SPI "Action", "GetName", g_variant_new("(i)", 0), "(s)");
    if (!id)
        return failure(s);
    const char *a;
    g_variant_get(id, "(&s)", &a);
    return g_ascii_strcasecmp(a, "click") && g_ascii_strcasecmp(a, "press") ? MD_REFUSED : MD_OK;
}
int32_t md_send(md_session *s, uint64_t gen, int32_t op, const char *role, const char *name,
                const char *value, int32_t x, int32_t y, int32_t x2, int32_t y2) {
    if (!gen)
        return MD_STALE;
    if (op < MD_PRESS || op > MD_MOVE)
        return MD_UNSUPPORTED;
    gboolean press = op == MD_PRESS, insert = op == MD_TEXT;
    if ((op == MD_SET || insert || op == MD_KEY) && !valid(value))
        return MD_REFUSED;
    if (s && s->parent && (op != MD_KEY || strcmp(value, "Escape")))
        return MD_REFUSED;
    if (press || op == MD_SET) {
        if (!valid(role) || !valid(name) || !*name)
            return MD_REFUSED;
        if (press ? strcmp(role, "button") && strcmp(role, "togglebutton") : strcmp(role, "textbox"))
            return MD_REFUSED;
    }
    int r = begin_read(s, gen, !press && op != MD_SET);
    if (r != MD_OK)
        return r;
    // A tree alone grants no input. Require a matching focused predicate
    // at this generation and recheck both paths before one foreground key.
    if (s->web_modal) {
        if (op != MD_KEY || !s->focus_path || s->focus_generation != gen)
            return MD_REFUSED;
        Query q = {.role = "textbox", .focused = TRUE, .observe_focus = TRUE, .observed = gen};
        r = resolve(s, &q);
        g_autofree char *dialog = q.dialog;
        g_autofree char *focus = q.hit;
        if (r != MD_OK)
            return r == MD_UNMET ? MD_REFUSED : r;
        if (!dialog || g_strcmp0(dialog, s->dialog_path) || strcmp(focus, s->focus_path) ||
            !HAS(q.state, ENABLED) || !HAS(q.state, SENSITIVE) || !HAS(q.state, EDITABLE))
            return MD_REFUSED;
        s->focus_generation = 0;
    }
    g_clear_pointer(&s->toggle_path, g_free);
    s->toggle_phase = 0;
    if (s->graph && op == MD_KEY) {
        r = validate_key(s, gen);
        if (r != MD_OK)
            return r;
    }
    if (!press && !insert && op != MD_SET) {
        r = guard(s, gen);
        return r == MD_OK ? x_send(s, gen, op, value, x, y, x2, y2) : r;
    }
    Query q = {.role = insert ? "textbox" : role, .name = insert ? NULL : name, .focused = insert};
    r = resolve(s, &q);
    if (r != MD_OK)
        return r == MD_UNMET ? MD_REFUSED : r;
    g_autofree char *path = q.hit;
    int caret = 0;
    if (press) {
        r = action(s, path);
        if (r != MD_OK)
            return r;
    } else if (insert) {
        g_autoptr(GVariant) offset =
            property(s, path, SPI "Text", "CaretOffset", G_VARIANT_TYPE_INT32);
        if (!offset || (caret = g_variant_get_int32(offset)) < 0)
            return MD_REFUSED;
        g_autoptr(GVariant) selections =
            call(s, s->owner, path, SPI "Text", "GetNSelections", NULL, "(i)");
        int n;
        if (!selections)
            return failure(s);
        g_variant_get(selections, "(i)", &n);
        if (n)
            return MD_UNSUPPORTED;
    }
    r = top(s, CURRENT, insert, NULL);
    if (r != MD_OK)
        return r;
    q.hit = NULL;
    r = resolve(s, &q);
    g_autofree char *again = q.hit;
    if (r != MD_OK || strcmp(path, again))
        return r == MD_OK || r == MD_UNMET ? MD_STALE : r;
    if (!HAS(q.state, ENABLED) || !HAS(q.state, SENSITIVE) || (!press && !HAS(q.state, EDITABLE)))
        return MD_REFUSED;
    r = guard(s, gen);
    if (r != MD_OK)
        return r;
    if (insert && s->x) {
        r = x_validate(s, TRUE);
        if (r != MD_OK)
            return r;
    }
    if (g_get_monotonic_time() + 1000 >= s->deadline)
        return MD_TIMEOUT;
    if (press && !strcmp(role, "togglebutton") && !HAS(q.state, CHECKED))
        s->toggle_path = g_strdup(path);
    // GTK's EditableText bridge takes a byte count for InsertText, even for Unicode.
    g_autoptr(GVariant) reply =
        call(s, s->owner, path, press ? SPI "Action" : SPI "EditableText",
             press    ? "DoAction"
             : insert ? "InsertText"
                      : "SetTextContents",
             press    ? g_variant_new("(i)", 0)
             : insert ? g_variant_new("(isi)", caret, value, (int)strlen(value))
                      : g_variant_new("(s)", value),
             "(b)");
    ++s->generation;
    gboolean ok = FALSE;
    if (reply)
        g_variant_get(reply, "(b)", &ok);
    return ok ? MD_OK : MD_UNKNOWN;
}
