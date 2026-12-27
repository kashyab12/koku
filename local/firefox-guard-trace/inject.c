// Insert after the fake provider, before focus_read.
static int injection;
static GVariant *observed(md_session *s) {
    GVariant *v = matches();
    if (scans != 2) return v;
    if (injection == 1 || injection == 2 || injection == 3 || injection == 6) {
        const char *path = injection == 1 ? "/other" : "/field";
        event(NULL, s->owner, path, SPI "Event.Object",
              injection == 3 ? "StateChanged" : "PropertyChange", NULL, s);
    }
    if (injection == 4 || injection == 6) {
        g_variant_unref(v);
        return rows("/field", TRUE);
    }
    if (injection == 5) {
        g_autoptr(GVariant) gone = g_variant_ref_sink(g_variant_new("((so))", s->owner, "/field"));
        event(NULL, s->owner, "/cache", SPI "Cache", "RemoveAccessible", gone, s);
    }
    if (injection == 7 || injection == 8)
        event(NULL, s->owner, injection == 7 ? "/field" : "/second",
              SPI "Event.Object", "PropertyChange", NULL, s);
    if (injection == 9) {
        g_variant_unref(v);
        return rows("/otherDialog", TRUE);
    }
    return v;
}
#undef focus_set
#define focus_set(s) ((s)->bus ? focus_set(s) : observed(s))
