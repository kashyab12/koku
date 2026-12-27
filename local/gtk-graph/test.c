#include <stdio.h>
#include "../../platform/linux/driver.c"

static void change(const char *what) {
    puts(what);
    fflush(stdout);
    g_assert_cmpint(getchar(), ==, 'y');
}

static int send_wrong(md_session *s) {
    return md_send(s, s->generation, MD_SET, "textbox", "Input", "wrong", 0, 0, 0, 0);
}

int main(int argc, char **argv) {
    gboolean chooser = argc == 3;
    md_session *s = NULL;
    gint64 end = g_get_monotonic_time() + 3 * G_TIME_SPAN_SECOND;
    while (md_open(atoi(argv[1]), chooser ? "Open File" : "Graph fixture",
                   chooser ? MD_ALLOW_FOREGROUND : 0, &s) != MD_OK) {
        g_assert_true(g_get_monotonic_time() < end);
        g_usleep(20000);
    }
    g_assert_nonnull(s->graph);
    g_dbus_connection_signal_unsubscribe(s->bus, s->subscription);
    s->subscription = 0;
    if (chooser) {
        g_assert_cmpint(md_probe(s, "button", "Cancel", NULL), ==, MD_OK);
        g_assert_cmpint(md_probe(s, "button", "Cancel", NULL), ==, MD_OK);
        g_assert_cmpuint(s->graph->hits, >, 0);
        change("duplicate");
        int r = md_send(s, s->generation, MD_KEY, NULL, NULL, "Escape", 0, 0, 0, 0);
        g_assert_cmpint(r, ==, MD_REFUSED);
        md_close(s);
        return 0;
    }
    g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_OK);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_OK);
    g_assert_cmpuint(s->graph->hits, ==, 1);
    g_autofree char *key = selector_key("textbox", "Other");
    GPtrArray *others = g_hash_table_lookup(s->graph->selectors, key);
    g_assert_nonnull(others);
    Vertex *other = g_ptr_array_index(others, 0);
    for (int i = 0; i < 1000; ++i)
        invalidate(s->graph, s->graph->key_path, SPI "Event.Object", "ChildrenChanged");
    g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_OK);
    g_assert_cmpuint(s->graph->hits, ==, 0);
    g_assert_true(others == g_hash_table_lookup(s->graph->selectors, key));
    g_assert_true(other == g_ptr_array_index(others, 0));
    char buffer[4096] = {0};
    uint32_t used;
    g_assert_cmpint(md_tree(s, buffer, sizeof buffer - 1, &used), ==, MD_OK);
    g_assert_null(strstr(buffer, "redaction marker"));
    g_assert_null(strstr(buffer, "Private"));
    for (int i = 0; i < 17; ++i)
        g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_OK);
    g_assert_cmpuint(s->graph->hits, ==, 0);
    change("value");
    g_assert_cmpint(validate_key(s, s->generation), ==, MD_STALE);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "initial"), ==, MD_UNMET);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "updated"), ==, MD_OK);
    change("duplicate");
    g_assert_cmpint(send_wrong(s), ==, MD_REFUSED);
    g_assert_cmpint(md_probe(s, "textbox", "Input", NULL), ==, MD_REFUSED);
    change("restore");
    g_assert_cmpint(md_probe(s, "textbox", "Input", "updated"), ==, MD_OK);
    change("disable");
    g_assert_cmpint(send_wrong(s), ==, MD_REFUSED);
    g_autofree char *before = g_strdup(s->graph->key_path);
    change("replace");
    g_assert_cmpint(send_wrong(s), ==, MD_STALE);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "updated"), ==, MD_OK);
    g_assert_false(g_hash_table_contains(s->graph->nodes, before));
    g_assert_cmpstr(before, !=, s->graph->key_path);
    change("modal");
    g_assert_cmpint(send_wrong(s), ==, MD_REFUSED);
    md_cancel(s);
    g_assert_cmpint(md_probe(s, "textbox", "Input", "updated"), ==, MD_CANCELLED);
    md_close(s);
}
