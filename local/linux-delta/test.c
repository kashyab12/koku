// Synthetic bridge replies exercise missing events without relying on GTK timing.
#include <stdio.h>
#include "../../platform/linux/driver.c"

static GVariant *entry(const char *parent, int index, int count, guint32 role, guint64 state) {
    GVariantBuilder states;
    g_variant_builder_init(&states, G_VARIANT_TYPE("au"));
    g_variant_builder_add(&states, "u", (guint32)state);
    g_variant_builder_add(&states, "u", (guint32)(state >> 32));
    return g_variant_ref_sink(g_variant_new("((so)(so)(so)iiassusau)", ":1.2", "/entry",
        ":1.2", ROOT, ":1.2", parent, index, count, NULL, "name", role, "", &states));
}

static void change(const char *what) {
    puts(what);
    fflush(stdout);
    g_assert_cmpint(getchar(), ==, 'y');
}

static void live(int pid) {
    md_session *s = NULL;
    gint64 end = g_get_monotonic_time() + 3 * G_TIME_SPAN_SECOND;
    while (md_open(pid, "Delta fixture", 0, &s) != MD_OK) {
        g_assert_true(g_get_monotonic_time() < end);
        g_usleep(20000);
    }
    g_assert_nonnull(s->edges);
    g_dbus_connection_signal_unsubscribe(s->bus, s->subscription);
    s->subscription = 0;
    g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_OK);
    g_assert_cmpuint(g_hash_table_size(s->edges), >, 0);
    char buffer[4097] = {0};
    uint32_t used;
    g_assert_cmpint(md_tree(s, buffer, sizeof buffer - 1, &used), ==, MD_OK);
    g_assert_null(strstr(buffer, "redaction marker"));
    g_assert_null(strstr(buffer, "Private"));
    change("value");
    g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_UNMET);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "updated"), ==, MD_OK);
    uint64_t generation = s->generation;
    change("duplicate");
    int status = md_send(s, generation, MD_SET, "textbox", "Input", "wrong", 0, 0, 0, 0);
    g_assert_true(status == MD_STALE || status == MD_REFUSED);
    g_assert_cmpint(md_probe(s, "textbox", "Input", NULL), ==, MD_REFUSED);
    g_assert_cmpuint(s->generation, >, generation);
    g_assert_cmpint(md_send(s, generation, MD_SET, "textbox", "Input", "wrong",
                            0, 0, 0, 0), ==, MD_STALE);
    change("modal");
    g_assert_cmpint(md_tree(s, buffer, sizeof buffer, &used), ==, MD_REFUSED);
    md_cancel(s);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "updated"), ==, MD_CANCELLED);
    md_close(s);
}

int main(int argc, char **argv) {
    if (argc == 2) {
        live(atoi(argv[1]));
        return 0;
    }
    g_autoptr(GHashTable) items = g_hash_table_new_full(g_str_hash, g_str_equal, NULL,
                                                       (GDestroyNotify)g_variant_unref);
    g_autoptr(GHashTable) edges = g_hash_table_new_full(g_str_hash, g_str_equal, NULL,
                                                       (GDestroyNotify)g_variant_unref);
    g_autoptr(GMainContext) context = g_main_context_new();
    g_autoptr(GCancellable) cancel = g_cancellable_new();
    md_session s = {.owner = ":1.2", .window = "/window", .edges = edges,
                    .context = context, .cancel = cancel, .generation = 1};
    GVariantBuilder b;
    g_variant_builder_init(&b, G_VARIANT_TYPE("a(so)"));
    g_variant_builder_add(&b, "(so)", s.owner, "/entry");
    g_autoptr(GVariant) children_list = g_variant_ref_sink(g_variant_builder_end(&b));
    guint64 visible = HAS(UINT64_MAX, VISIBLE) | HAS(UINT64_MAX, SHOWING);
    g_hash_table_insert(items, "/entry", entry("/window", 0, 0, ATSPI_ROLE_ENTRY, visible));
    g_assert_true(same_edges(&s, items, "/window", children_list, 1));
    g_assert_false(same_edges(&s, items, "/window", children_list, 2));
    g_assert_false(same_edges(&s, items, "/other", children_list, 1));
    g_hash_table_replace(items, "/entry", entry("/window", 1, 0, ATSPI_ROLE_ENTRY, visible));
    g_assert_false(same_edges(&s, items, "/window", children_list, 1));
    g_hash_table_remove_all(items);
    g_assert_false(same_edges(&s, items, "/window", children_list, 1));

    Query q = {.role = "textbox", .name = "name", .items = items, .remaining = 16};
    g_hash_table_insert(items, "/entry", entry("/window", 0, 0, ATSPI_ROLE_ENTRY, visible));
    g_assert_cmpint(walk(&s, &q, children_list, 0), ==, MD_OK);
    g_assert_cmpstr(q.hit, ==, "/entry");
    g_assert_cmpint(walk(&s, &q, children_list, 0), ==, MD_REFUSED);
    g_clear_pointer(&q.hit, g_free);
    g_hash_table_replace(items, "/entry", entry("/window", 0, 1, ATSPI_ROLE_PASSWORD_TEXT, visible));
    g_assert_cmpint(walk(&s, &q, children_list, 0), ==, MD_OK);
    g_assert_null(q.hit);
    g_hash_table_replace(items, "/entry", entry("/window", 0, 0, ATSPI_ROLE_ENTRY,
                                                visible | HAS(UINT64_MAX, MODAL)));
    g_assert_cmpint(walk(&s, &q, children_list, 0), ==, MD_REFUSED);
    g_hash_table_replace(items, "/entry", entry("/window", 0, 0, ATSPI_ROLE_ENTRY,
                                                visible | HAS(UINT64_MAX, DEFUNCT)));
    g_assert_cmpint(walk(&s, &q, children_list, 0), ==, MD_REFUSED);
    g_hash_table_insert(edges, "/window", g_variant_ref(children_list));
    g_hash_table_insert(edges, "/other", g_variant_ref(children_list));
    event(NULL, s.owner, "/window", SPI "Event.Object", "BoundsChanged", NULL, &s);
    g_assert_cmpuint(g_hash_table_size(edges), ==, 2);
    event(NULL, s.owner, "/window", SPI "Event.Object", "ChildrenChanged", NULL, &s);
    g_assert_false(g_hash_table_contains(edges, "/window"));
    g_assert_true(g_hash_table_contains(edges, "/other"));
    event(NULL, BUS, "/", BUS, "NameOwnerChanged", NULL, &s);
    g_assert_cmpuint(g_hash_table_size(edges), ==, 0);
    g_assert_cmpint(guard(&s, 0), ==, MD_STALE);
    md_cancel(&s);
    g_assert_cmpint(guard(&s, 0), ==, MD_CANCELLED);
}
