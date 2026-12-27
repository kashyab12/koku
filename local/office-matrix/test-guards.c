// A collapsed GTK popover must be distinguishable from an actual modal
// even when the toolkit supplies incomplete state.
#include "../../platform/linux/driver.c"

static guint32 parent_role = ATSPI_ROLE_TOGGLE_BUTTON;
static guint64 parent_state;
static const char *parent_owner = ":1.2";
static int coordinate = G_MININT;

GVariant *__wrap_g_dbus_connection_call_sync(
    GDBusConnection *bus, const gchar *owner, const gchar *path, const gchar *iface,
    const gchar *method, GVariant *params, const GVariantType *type, GDBusCallFlags flags,
    gint timeout, GCancellable *cancel, GError **error) {
    (void)bus;
    (void)iface;
    (void)type;
    (void)flags;
    (void)timeout;
    (void)cancel;
    (void)error;
    g_assert_cmpstr(owner, ==, ":1.2");
    if (params)
        g_variant_unref(g_variant_ref_sink(params));
    if (!strcmp(path, "/toggle")) {
        if (!strcmp(method, "GetRole"))
            return g_variant_ref_sink(g_variant_new("(u)", parent_role));
        g_assert_cmpstr(method, ==, "GetState");
        guint32 data[] = {parent_state, parent_state >> 32};
        return g_variant_ref_sink(g_variant_new("(@au)",
            g_variant_new_fixed_array(G_VARIANT_TYPE_UINT32, data, 2, sizeof(guint32))));
    }
    g_assert_cmpstr(path, ==, "/panel");
    if (!strcmp(method, "Get"))
        return g_variant_ref_sink(g_variant_new("(v)", g_variant_new("(so)", parent_owner, "/toggle")));
    if (!strcmp(method, "GetAttributes"))
        return g_variant_ref_sink(g_variant_new_parsed("({'toolkit': 'gtk'},)"));
    g_assert_cmpstr(method, ==, "GetExtents");
    return g_variant_ref_sink(g_variant_new("((iiii))", coordinate, coordinate, 1, 1));
}

#define BIT(flag) (UINT64_C(1) << ATSPI_STATE_##flag)
int main(void) {
    md_session s = {.owner = ":1.2", .deadline = g_get_monotonic_time() + G_TIME_SPAN_SECOND};
    Node n = {.path = "/panel"};
    g_autoptr(GVariant) empty = g_variant_ref_sink(g_variant_new("(a(so))", NULL));
    n.children.reply = empty;
    guint64 modal = BIT(MODAL) | BIT(SENSITIVE) | BIT(ENABLED);
    guint32 panel = ATSPI_ROLE_PANEL;
    g_assert_true(collapsed_popover(&s, &n, panel, modal, ""));
    g_assert_false(collapsed_popover(&s, &n, ATSPI_ROLE_DIALOG, modal, ""));
    g_assert_false(collapsed_popover(&s, &n, panel, modal, "dialog"));
    guint64 live[] = {BIT(ACTIVE), BIT(VISIBLE), BIT(SHOWING), BIT(FOCUSED), BIT(FOCUSABLE)};
    for (size_t i = 0; i < G_N_ELEMENTS(live); ++i)
        g_assert_false(collapsed_popover(&s, &n, panel, modal | live[i], ""));
    coordinate = 0;
    g_assert_false(collapsed_popover(&s, &n, panel, modal, ""));
    coordinate = G_MININT;
    parent_state = BIT(CHECKED);
    g_assert_false(collapsed_popover(&s, &n, panel, modal, ""));
    parent_state = 0;
    parent_role = ATSPI_ROLE_DIALOG;
    g_assert_false(collapsed_popover(&s, &n, panel, modal, ""));
    parent_role = ATSPI_ROLE_TOGGLE_BUTTON;
    parent_owner = ":1.3";
    g_assert_false(collapsed_popover(&s, &n, panel, modal, ""));
    parent_owner = ":1.2";
    g_autoptr(GVariant) child = g_variant_ref_sink(g_variant_new_parsed("([(':1.2', objectpath '/child')],)"));
    n.children.reply = child;
    g_assert_false(collapsed_popover(&s, &n, panel, modal, ""));
    guint64 field = BIT(EDITABLE) | BIT(ENABLED) | BIT(FOCUSED) | BIT(FOCUSABLE);
    g_assert_true(focused_paragraph(field));
    g_assert_false(focused_paragraph(field | BIT(READ_ONLY)));
    g_assert_false(focused_paragraph(field & ~BIT(FOCUSED)));
    g_assert_false(focused_paragraph(field & ~BIT(EDITABLE)));
    g_assert_false(focused_paragraph(field & ~BIT(ENABLED)));
    g_assert_cmpint(md_probe(NULL, "button-pixels", "Save", "bad"), ==, MD_REFUSED);
    g_assert_cmpint(md_probe(NULL, "focused-paragraph", "", NULL), ==, MD_REFUSED);
    return 0;
}
