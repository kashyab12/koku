"""Run in the disconnected builder after parity.py. Reuse its compile harness."""
from membership import sets, difference, describe, relation, review

exec(open("parity.py").read().split('base, _ = run(')[0])
assert __debug__
fake = fake.replace("    if (scans != 2) return v;", """
    if (scans != 2) return v;
    if (injection >= 10) {
        const char *left = "/dialog", *right = "/second";
        if (injection == 10) left = NULL;
        if (injection == 11) left = "/second";
        if (injection == 12) { left = "/second"; right = "/dialog"; }
        if (injection == 13) left = "/browser";
        if (injection == 14) left = "/field";
        if (injection == 15) left = "/doc";
        if (injection == 16 || injection == 17) {
            g_autoptr(GVariant) payload = g_variant_ref_sink(g_variant_new("(siiva{sv})",
                injection == 16 ? "remove" : "add", 3, 0,
                g_variant_new("(so)", s->owner, injection == 16 ? "/second" : "/browser"), NULL));
            event(NULL, s->owner, "/dialog", SPI "Event.Object", "ChildrenChanged", payload, s);
        }
        GVariantBuilder b;
        g_variant_builder_init(&b, G_VARIANT_TYPE("a(so)"));
        if (injection == 18)
            g_variant_builder_add(&b, "(so)", s->owner, "/browser");
        if (injection == 19) left = right = NULL;
        if (injection == 20) {
            g_variant_builder_add(&b, "(so)", ":1.9", left);
            left = NULL;
        }
        if (left) g_variant_builder_add(&b, "(so)", s->owner, left);
        if (right) g_variant_builder_add(&b, "(so)", s->owner, right);
        g_variant_unref(v);
        return g_variant_ref_sink(g_variant_builder_end(&b));
    }""")
cases = cases.replace("    clear_focus(&f);", """
    for (injection = 10; injection <= 20; ++injection) {
        WebFocus trial = f;
        md_session check = session;
        check.web = &trial;
        scans = 0;
#ifdef FAIL
        remember("/browser", ATSPI_ROLE_PUSH_BUTTON, 0, 1, 0);
#endif
        g_assert_cmpint(read_case(&check, "changed"), ==, MD_STALE);
        g_assert_cmpint(scans, ==, 2);
        g_assert_cmpint(sends, ==, 1);
    }
    injection = 0;
    clear_focus(&f);""")
cases = cases.replace("    logbook.m = G_N_ELEMENTS(logbook.events);", """
    char path[200];
    memset(path, 'a', sizeof path);
    path[0] = '/';
    path[199] = 0;
    g_assert_null(lookup(path));
    for (guint j = 0; j < G_N_ELEMENTS(book.slots); ++j) {
        g_snprintf(path, sizeof path, "/x%u", j);
        g_assert_cmpuint(lookup(path)->last.id, ==, j+1);
    }
    g_assert_null(lookup("/full"));
    g_assert_cmpuint(lookup("/x0")->last.id, ==, 1);
    g_assert_cmpuint(book.dropped, ==, 2);
    logbook.m = G_N_ELEMENTS(logbook.events);""")
base, _ = run("original.c")
test, log = run("driver.c")
assert base == test and (test, log) == run("driver.c")
assert all(word not in log for word in ("/dialog", "/field", "/second", "/browser", ":1.2", "Reference"))
lines = log.split("OBS overflow")[0].splitlines()
pairs = sets(lines)
guards = [l.split() for l in lines if l.startswith("OBS G ")]
i = max(pairs)-1  # Last modal positive and negative after the injections
start = i-11
def case(n):
    return pairs[start+n-10]
assert [difference(case(k))[0] for k in range(10,21)] == [
    "changed", "duplicate", "reordered", "changed", "changed", "changed", "same", "same",
    "changed", "changed", "unresolved"]
assert [guards[start+k-11][-1] for k in range(10,21)] == [
    "confirm.count", "confirm.modal.path", "confirm.modal.path", "confirm.modal.path",
    "confirm.modal.path", "confirm.modal.path", "invalidated", "invalidated",
    "confirm.count", "confirm.count", "confirm.modal.owner"]
dialog, focus = case(10)["A"]
assert dialog.role == 16 and "modal" in describe(dialog)
assert focus.role == 79 and "focused" in describe(focus)
assert difference(case(10))[1:] == ([dialog.id], [])
assert difference(case(11))[1:] == ([dialog.id], [focus.id])
assert difference(case(12))[1:] == ([], [])
assert "outside-web" in describe(case(13)["B"][0])
assert "page" in describe(case(14)["B"][0])
assert "document" in describe(case(15)["B"][0])
assert relation(focus,case(16)) == "AB" and relation(case(13)["B"][0],case(17)) == "-"
assert any(g[-1] == "edge.missing" and g[-3] == "reverse.edge" and
           difference(pairs[int(g[2])])[0] == "incomplete" for g in guards)
assert difference(case(18))[1:] == ([], [case(13)["B"][0].id])
assert difference(case(19))[1:] == ([dialog.id, focus.id], [])
assert case(20)["B"][0].id == 0
assert "OBS MEnd 4096 0 0 2" in log
assert any(g[-1] == "focus" for g in guards)
print("identical status, scans, sends, generation and deterministic trace", test.count("probe "), test.count("send "))
review(lines, foreign=1)
print(log)
