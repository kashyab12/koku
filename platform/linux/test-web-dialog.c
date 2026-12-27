// Feed the live walker synthetic AT-SPI batches. No X server or bus.
#include "driver.c"

#define BIT(flag) (UINT64_C(1) << ATSPI_STATE_##flag)
#define LIVE (BIT(VISIBLE) | BIT(SHOWING) | BIT(ENABLED) | BIT(SENSITIVE))

static void add(md_session *s, Batch *batch, int depth, const char *path, guint32 role,
                guint64 state, const char *child) {
    s->paths->depth[batch->count] = depth;
    Node *node = &batch->nodes[batch->count++];
    node->path = path;
    node->role.reply = g_variant_ref_sink(g_variant_new("(u)", role));
    node->name.reply = g_variant_ref_sink(g_variant_new("(v)", g_variant_new_string(path)));
    GVariantBuilder words;
    g_variant_builder_init(&words, G_VARIANT_TYPE("au"));
    g_variant_builder_add(&words, "u", (guint32)state);
    g_variant_builder_add(&words, "u", (guint32)(state >> 32));
    node->state.reply = g_variant_ref_sink(g_variant_new("(au)", &words));
    GVariantBuilder children;
    g_variant_builder_init(&children, G_VARIANT_TYPE("a(so)"));
    if (child)
        g_variant_builder_add(&children, "(so)", s->owner, child);
    node->children.reply = g_variant_ref_sink(g_variant_new("(a(so))", &children));
}

enum Case { FOCUS, TREE, BACKGROUND, DUPLICATE, HIDDEN, NONWEB, NO_PERMISSION,
            INSERT, SELECTOR, INVALIDATED, MISSING };

static void check(enum Case test, int expected) {
    PathPlan plan = {0};
    md_session s = {.owner = ":1.2", .paths = &plan, .generation = 7,
                    .flags = test == NO_PERMISSION ? 0 : MD_ALLOW_FOREGROUND};
    g_auto(Batch) batch = {0};
    g_autoptr(JsonBuilder) tree = json_builder_new();
    json_builder_begin_array(tree);
    Query q = {.role = "textbox", .name = "/note", .remaining = 16, .plan = &batch,
               .tree = test == TREE ? tree : NULL, .focused = test != SELECTOR,
               .observe_focus = test != SELECTOR && test != INSERT && test != TREE,
               .observed = test == INVALIDATED ? 6 : 7};
    GVariantBuilder roots;
    g_variant_builder_init(&roots, G_VARIANT_TYPE("a(so)"));
    g_variant_builder_add(&roots, "(so)", s.owner, "/dialog");
    add(&s, &batch, 1, "/dialog", ATSPI_ROLE_DIALOG,
        (LIVE | BIT(MODAL)) & ~(test == HIDDEN ? BIT(SHOWING) : 0), "/note");
    add(&s, &batch, 2, "/note", test == TREE ? ATSPI_ROLE_PANEL : ATSPI_ROLE_ENTRY,
        LIVE | BIT(FOCUSED) | BIT(EDITABLE), NULL);
    g_variant_builder_add(&roots, "(so)", s.owner, "/outside");
    add(&s, &batch, 1, "/outside", test == DUPLICATE ? ATSPI_ROLE_DIALOG : ATSPI_ROLE_PANEL,
        LIVE | (test == BACKGROUND ? BIT(FOCUSED) : test == DUPLICATE ? BIT(MODAL) : 0), NULL);
    if (test == INVALIDATED || test == MISSING)
        g_clear_pointer(&batch.nodes[0].state.reply, g_variant_unref);
    g_autoptr(GCancellable) cancel = g_cancellable_new();
    s.cancel = cancel;
    s.deadline = g_get_monotonic_time() + G_TIME_SPAN_SECOND;
    g_autoptr(GVariant) list = g_variant_ref_sink(g_variant_builder_end(&roots));
    int r = walk(&s, &q, list, 1, test == NONWEB ? ATSPI_ROLE_PANEL : ATSPI_ROLE_DOCUMENT_WEB,
                 test != NONWEB, FALSE);
    g_assert_cmpint(r, ==, expected);
    g_assert_cmpint(q.invalidated, ==, test == INVALIDATED);
    g_assert_null(s.focus_path);
    if (test == FOCUS) {
        g_assert_cmpstr(q.hit, ==, "/note");
        g_assert_cmpstr(q.dialog, ==, "/dialog");
    }
    if (test == TREE) {
        json_builder_end_array(tree);
        g_autoptr(JsonNode) root = json_builder_get_root(tree);
        g_autofree char *json = json_to_string(root, FALSE);
        g_assert_nonnull(strstr(json, "/note"));
        g_assert_null(strstr(json, "/outside"));
    }
    g_free(q.hit);
    g_free(q.dialog);
}

int main(void) {
    check(FOCUS, MD_OK);
    check(TREE, MD_OK);
    check(BACKGROUND, MD_REFUSED);
    check(DUPLICATE, MD_REFUSED);
    check(HIDDEN, MD_REFUSED);
    check(NONWEB, MD_REFUSED);
    check(NO_PERMISSION, MD_REFUSED);
    check(INSERT, MD_REFUSED);
    check(SELECTOR, MD_REFUSED);
    check(INVALIDATED, MD_STALE);
    check(MISSING, MD_UNKNOWN);
}
