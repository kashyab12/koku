#include "platform/linux/driver.c"
#include <assert.h>
#include <stdio.h>

static void notify(md_session *s, const char *path, const char *signal, gboolean lost) {
    s->editor_changed = FALSE;
    event(NULL, s->owner, path, SPI "Event.Object", signal, NULL, s);
    assert(s->editor_changed == lost);
}

static void remove_node(md_session *s, const char *owner, const char *path, gboolean lost) {
    s->editor_changed = FALSE;
    g_autoptr(GVariant) body = g_variant_ref_sink(g_variant_new("((so))", owner, path));
    event(NULL, s->owner, "/cache", SPI "Cache", "RemoveAccessible", body, s);
    assert(s->editor_changed == lost);
}

int main(void) {
    char *chain[] = {"/editor", "/document", "/frame", NULL};
    md_session s = {.editor = chain, .owner = ":1.1", .title = "● A4172.txt"};
    notify(&s, "/other", "ChildrenChanged", FALSE);
    notify(&s, "/document", "ChildrenChanged", TRUE);
    notify(&s, "/other", "StateChanged", TRUE);
    notify(&s, "/editor", "TextChanged", TRUE);
    remove_node(&s, s.owner, "/editor", TRUE);
    remove_node(&s, s.owner, "/document", TRUE);
    remove_node(&s, ":1.2", "/other", TRUE);
    remove_node(&s, s.owner, "/other", FALSE);
    GVariantBuilder children;
    g_variant_builder_init(&children, G_VARIANT_TYPE("a(so)"));
    g_variant_builder_add(&children, "(so)", s.owner, "/editor");
    g_variant_builder_add(&children, "(so)", s.owner, "/editor");
    g_autoptr(GVariant) list = g_variant_ref_sink(g_variant_builder_end(&children));
    assert(edge(&s, list, "/editor") == MD_STALE);
    assert(edge(&s, list, "/decoy") == MD_STALE);
    g_setenv("MD_EDITOR_PILOT", "1", TRUE);
    s.save_ready = 9;
    s.save_spent = TRUE;
    assert(md_send(&s, 9, MD_KEY, NULL, NULL, "Control+s", 0, 0, 0, 0) == MD_REFUSED);
    s.save_spent = FALSE;
    s.cancel = g_cancellable_new();
    g_cancellable_cancel(s.cancel);
    assert(md_send(&s, 9, MD_KEY, NULL, NULL, "Control+s", 0, 0, 0, 0) == MD_CANCELLED);
    g_object_unref(s.cancel);
    puts("EDITOR_OK");
}
