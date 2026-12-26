// Diagnostic session only. Interpose on the adapter's GDBus subscriptions so
// each recorded event is one the driver actually processed on its private loop.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>
#include "internal.h"

static GDBusSignalCallback original;
static md_session *bound;
static gboolean recording;

static void observe(GDBusConnection *bus, const gchar *sender, const gchar *path,
                    const gchar *iface, const gchar *signal, GVariant *params, gpointer data) {
    uint64_t before = bound->generation;
    original(bus, sender, path, iface, signal, params, data);
    if (recording && bound->generation != before) {
        const char *detail = "";
        int state = 0;
        if (g_variant_is_of_type(params, G_VARIANT_TYPE("(siiva{sv})"))) {
            g_variant_get_child(params, 0, "&s", &detail);
            g_variant_get_child(params, 1, "i", &state);
        }
        const char *kind = "";
        g_autoptr(GVariant) payload = NULL;
        if (!strcmp(signal, "TextChanged") && g_variant_is_of_type(params, G_VARIANT_TYPE("(siiva{sv})"))) {
            g_variant_get_child(params, 3, "v", &payload);
            if (g_variant_is_of_type(payload, G_VARIANT_TYPE_STRING)) {
                const char *text = g_variant_get_string(payload, NULL);
                if (*text && strspn(text, "0123456789") == strlen(text))
                    kind = ":digits";
            }
        }
        fprintf(stderr, "EVENT %s:%s:%d%s\n", signal, detail, state, kind);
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
        bound = data;
        cb = observe;
    }
    return real(bus, sender, iface, member, path, arg, flags, cb, data, destroy);
}

void trace_begin(void) {
    g_assert(bound);
    recording = TRUE;
}

uint64_t trace_end(void) {
    recording = FALSE;
    return bound->generation;
}
