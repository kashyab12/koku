static int sends, scans;
static gboolean moved, duplicate, replaced, detached, changed, focus_lost, race, role_changed;
static gboolean modal, wrong_modal;
static int pending;
static GVariant *rows(const char *path, gboolean extra) {
    GVariantBuilder b;
    g_variant_builder_init(&b, G_VARIANT_TYPE("a(so)"));
    if (path)
        g_variant_builder_add(&b, "(so)", ":1.2", path);
    if (extra)
        g_variant_builder_add(&b, "(so)", ":1.2", "/second");
    return g_variant_ref_sink(g_variant_builder_end(&b));
}

static GVariant *matches(void) {
    ++scans;
    if (modal)
        return rows("/dialog", TRUE);
    return rows(moved || (race && scans == 2) ? "/different" : "/field", duplicate);
}
static GVariant *parent_of(const char *path) {
    const char *up = !strcmp(path, "/second") ? "/dialog" :
                     !strcmp(path, "/dialog") || !strcmp(path, "/field") ? "/doc" : "/window";
    return g_variant_ref_sink(g_variant_new("(so)", ":1.2", up));
}
static int batch_reply(Batch *batch, GVariant **roots) {
    *roots = rows(replaced ? "/new" : "/doc", FALSE);
    for (guint i = 0; i < batch->count; ++i) {
        Node *n = &batch->nodes[i];
        guint32 role = i ? ATSPI_ROLE_DOCUMENT_WEB : role_changed ? ATSPI_ROLE_TEXT : ATSPI_ROLE_ENTRY;
        if (modal && i == 1)
            role = ATSPI_ROLE_DIALOG;
        n->role.reply = g_variant_ref_sink(g_variant_new("(u)", role));
        guint64 state = HAS(UINT64_MAX, SHOWING) | HAS(UINT64_MAX, VISIBLE) |
                        HAS(UINT64_MAX, ENABLED) | HAS(UINT64_MAX, SENSITIVE);
        if (!i) {
            state |= HAS(UINT64_MAX, EDITABLE);
            if (!focus_lost)
                state |= HAS(UINT64_MAX, FOCUSED);
        }
        if (role == ATSPI_ROLE_DIALOG && !wrong_modal)
            state |= HAS(UINT64_MAX, MODAL);
        guint32 words[] = {state, state >> 32};
        n->state.reply = g_variant_ref_sink(g_variant_new("(@au)",
            g_variant_new_fixed_array(G_VARIANT_TYPE_UINT32, words, 2, 4)));
        n->name.reply = g_variant_ref_sink(g_variant_new("(v)", g_variant_new_string("Reference")));
        n->children.reply = g_variant_ref_sink(g_variant_new("(@a(so))",
            rows(i && !detached ? batch->nodes[i - 1].path : NULL, FALSE)));
    }
    return MD_OK;
}
static int deliver(md_session *s) {
    ++sends;
    ++s->generation;
    return MD_OK;
}
#define focus_set(s) ((s)->bus ? focus_set(s) : matches())
#define property(s,p,...) parent_of(p)
#define enumerate(s,b,d,r) batch_reply(b,r)
#define read_text(s,p,l,v) (*(v) = g_strdup(changed ? "changed" : "initial"), MD_OK)
#define md_wait(s,g,t,v) ((void)(v), MD_TIMEOUT)
#define begin_read(s,g,f) ((g) && (g) != (s)->generation ? MD_STALE : MD_OK)
#define x_validate(...) MD_OK
#define guard(s,g) (pending ? pending : ((g) && (g) != (s)->generation ? MD_STALE : MD_OK))
#define x_send(s,...) deliver(s)
