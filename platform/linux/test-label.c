// Link with --wrap=g_dbus_connection_call_sync. Exercise the actual reader
// without requiring a toolkit to destroy an object mid-scan on cue.
#include "driver.c"

static int calls, text_error;
static gboolean empty;
static gint32 before, after;
static const char *const *interfaces;

GVariant *__wrap_g_dbus_connection_call_sync(
    GDBusConnection *bus, const gchar *owner, const gchar *path, const gchar *iface,
    const gchar *method, GVariant *params, const GVariantType *type, GDBusCallFlags flags,
    gint timeout, GCancellable *cancel, GError **error) {
    (void)bus;
    (void)type;
    (void)flags;
    (void)timeout;
    (void)cancel;
    g_assert_cmpstr(owner, ==, ":1.2");
    g_assert_cmpstr(path, ==, "/label");
    ++calls;
    if (empty && calls > 1 && calls != 3) {
        g_assert_cmpstr(method, ==, "Get");
        g_variant_unref(g_variant_ref_sink(params));
        return g_variant_ref_sink(g_variant_new("(v)", g_variant_new_int32(calls == 2 ? before : after)));
    }
    if (calls == 1 || empty) {
        g_assert_cmpstr(iface, ==, SPI "Text");
        g_assert_cmpstr(method, ==, "GetText");
        gint32 start, end;
        g_variant_get(params, "(ii)", &start, &end);
        g_assert_cmpint(start, ==, 0);
        g_assert_cmpint(end, ==, calls == 1 ? LIMIT + 1 : before);
        g_variant_unref(g_variant_ref_sink(params));
        if (empty && calls == 1)
            return g_variant_ref_sink(g_variant_new("(s)", ""));
        if (!text_error)
            return g_variant_ref_sink(g_variant_new("(s)", "£27"));
        g_set_error_literal(error, G_DBUS_ERROR, text_error, "read failed");
        return NULL;
    }
    g_assert_cmpstr(iface, ==, ACC);
    g_assert_cmpstr(method, ==, "GetInterfaces");
    return interfaces ? g_variant_ref_sink(g_variant_new("(^as)", interfaces)) : NULL;
}

static void check(gboolean optional, int code, const char *const *list, int status, int count) {
    g_autoptr(GCancellable) cancel = g_cancellable_new();
    md_session s = {.owner = ":1.2", .cancel = cancel,
                    .deadline = g_get_monotonic_time() + G_TIME_SPAN_SECOND};
    calls = 0;
    text_error = code;
    interfaces = list;
    g_autofree char *value = NULL;
    g_assert_cmpint(read_text(&s, "/label", optional, &value), ==, status);
    g_assert_cmpint(calls, ==, count);
    if (status == MD_OK)
        g_assert_cmpstr(value, ==, code ? NULL : empty && !before ? "" : "£27");
}

int main(void) {
    const char *name_only[] = {ACC, SPI "Action", NULL};
    const char *text[] = {ACC, SPI "Text", NULL};
    const char *invalid[] = {SPI "Action", NULL};
    check(TRUE, 0, NULL, MD_OK, 1);
    check(FALSE, 0, NULL, MD_OK, 1);
    check(FALSE, G_DBUS_ERROR_UNKNOWN_OBJECT, name_only, MD_UNKNOWN, 1);
    check(TRUE, G_DBUS_ERROR_ACCESS_DENIED, name_only, MD_UNKNOWN, 1);
    check(TRUE, G_DBUS_ERROR_UNKNOWN_OBJECT, NULL, MD_UNKNOWN, 2);
    check(TRUE, G_DBUS_ERROR_UNKNOWN_OBJECT, invalid, MD_UNKNOWN, 2);
    check(TRUE, G_DBUS_ERROR_UNKNOWN_OBJECT, text, MD_UNKNOWN, 2);
    check(TRUE, G_DBUS_ERROR_UNKNOWN_OBJECT, name_only, MD_OK, 2);
    check(TRUE, G_DBUS_ERROR_UNKNOWN_INTERFACE, name_only, MD_OK, 2);
    check(TRUE, G_DBUS_ERROR_UNKNOWN_METHOD, name_only, MD_OK, 2);
    empty = TRUE;
    check(FALSE, 0, NULL, MD_OK, 2);
    before = LIMIT + 1;
    check(FALSE, 0, NULL, MD_REFUSED, 2);
    before = 4;
    check(FALSE, 0, NULL, MD_REFUSED, 3);
    before = 3;
    check(FALSE, 0, NULL, MD_STALE, 4);
    after = 3;
    check(FALSE, 0, NULL, MD_OK, 4);
    return 0;
}
