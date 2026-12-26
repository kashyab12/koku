// One adapter, one private context. Interpose only in the disposable experiment.
// Every event still runs the real callback. No payloads or paths leave the process.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <string.h>
#include "internal.h"

static GDBusSignalCallback original;
static md_session *session;
static gboolean pending;
static unsigned bounds, other;

static void observe(GDBusConnection *bus, const gchar *sender, const gchar *path,
                    const gchar *iface, const gchar *signal, GVariant *params, gpointer data) {
    uint64_t before = session->generation;
    original(bus, sender, path, iface, signal, params, data);
    if (before == session->generation)
        return;
    if (!strcmp(signal, "BoundsChanged")) {
        pending = FALSE;
        ++bounds;
    } else {
        if (!strcmp(signal, "TextChanged"))
            pending = TRUE;
        ++other;
    }
}

guint g_dbus_connection_signal_subscribe(GDBusConnection *bus, const gchar *sender,
        const gchar *iface, const gchar *member, const gchar *path, const gchar *arg,
        GDBusSignalFlags flags, GDBusSignalCallback cb, gpointer data, GDestroyNotify destroy) {
    __typeof__(&g_dbus_connection_signal_subscribe) real =
        dlsym(RTLD_NEXT, "g_dbus_connection_signal_subscribe");
    if (sender && !iface && !member && !path && !arg && !destroy) {
        g_assert(!original);
        original = cb;
        session = data;
        cb = observe;
    }
    return real(bus, sender, iface, member, path, arg, flags, cb, data, destroy);
}

int layout_pending(void) {
    g_assert(session);
    return pending;
}
void reset_events(void) { bounds = other = 0; }
unsigned bounds_count(void) { return bounds; }
unsigned other_count(void) { return other; }
