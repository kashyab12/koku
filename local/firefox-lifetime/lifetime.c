// Model the owner-filtered callback while the modal hides the page.
static void lifetime_cases(void) {
    for (int i = 0; i < 5; i++) {
        WebFocus focus = {.target = "/memo", .page = "/field", .document = "/doc",
                          .change = OPEN_MODAL, .sent = TRUE};
        md_session session = {.web = &focus, .owner = ":1.2", .generation = 4};
        const char *path[] = {"/other", "/field", "/field", "/doc", "/field"};
        g_autoptr(GVariant) payload = g_variant_ref_sink(i == 1 ?
            g_variant_new("(so)", ":1.2", path[i]) :
            g_variant_new("((so))", i == 4 ? ":1.3" : ":1.2", path[i]));
        // A foreign payload with the same path still revokes in P9b.
        for (int repeat = 0; repeat < 2; repeat++) {
            event(NULL, session.owner, "/cache", SPI "Cache", "RemoveAccessible", payload, &session);
            g_assert_cmpint(session.lost, ==, i != 0);
        }
        if (i) {
            // A remount under the same name and path cannot undo observed removal.
            modal = TRUE;
            focus.hinted = TRUE;
            g_assert_cmpint(probe_case(&session, "initial"), ==, MD_STALE);
            g_assert_cmpint(press_case(&session), <, 0);
            modal = FALSE;
        }
        g_assert_cmpint(sends, ==, 0);
    }
    g_print("modal lifetime controls passed\n");
}
