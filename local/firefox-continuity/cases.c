static void notification(md_session *s, const char *source, const char *signal,
                         const char *detail, const char *child, gboolean coalesced) {
    g_autoptr(GVariant) params = g_variant_ref_sink(g_variant_new("(siiva{sv})",
        detail, 1, 0, g_variant_new("(so)", s->owner, child), NULL));
    guint64 before = s->generation;
    event(NULL, s->owner, source, SPI "Event.Object", signal, params, s);
    g_assert_cmpuint(s->generation, ==, before + !coalesced);
    s->generation = before;
}

static void scope_cases(md_session *s) {
    s->web->validating = (const char *const *)s->web->chain;
    notification(s, "/outside", "StateChanged", "enabled", "/other", TRUE);
    g_assert_false(s->web->invalidated);
    s->web->validating = NULL;
    notification(s, "/outside", "PropertyChange", "accessible-name", "/other", TRUE);
    notification(s, "/outside", "ChildrenChanged", "add", "/other", TRUE);
    notification(s, "/field", "PropertyChange", "accessible-name", "/other", FALSE);
    notification(s, "/doc", "ChildrenChanged", "add", "/other", FALSE);
    notification(s, "/outside", "ChildrenChanged", "remove", "/field", FALSE);
    notification(s, "/outside", "StateChanged", "focused", "/other", FALSE);
    notification(s, "/outside", "StateChanged", "modal", "/other", FALSE);
    notification(s, "/outside", "StateChanged", "unknown", "/other", FALSE);
    notification(s, ROOT, "PropertyChange", "accessible-name", "/other", FALSE);
    s->web->sealed = TRUE;
    notification(s, "/outside", "StateChanged", "enabled", "/other", FALSE);
    s->web->sealed = FALSE;
}

static int probe_case(md_session *s, const char *text) {
    return md_probe(s, "focused-textbox", "Reference", text);
}
static int press_case(md_session *s) {
    return md_send(s, 4, MD_KEY, NULL, NULL, "x", 0, 0, 0, 0);
}
static void arm(md_session *s) {
    g_assert_cmpint(probe_case(s, "initial"), ==, MD_OK);
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_UNMET);
}
int main(void) {
    WebFocus f = {.target = g_strdup("/field"), .document = g_strdup("/doc"),
                  .name = g_strdup("Reference"), .generation = 4, .role = ATSPI_ROLE_ENTRY,
                  .value = g_compute_checksum_for_string(G_CHECKSUM_SHA256, "initial", -1)};
    f.chain = g_strsplit("/field /doc /window", " ", -1);
    md_session session = {.web = &f, .owner = ":1.2", .window = "/window",
                          .single_window = TRUE, .generation = 4, .deadline = G_MAXINT64};
    md_session *s = &session;
    scope_cases(s);
    g_assert_cmpint(press_case(s), ==, MD_REFUSED);
    g_assert_cmpint(probe_case(s, "initial"), ==, MD_OK);
    g_assert_cmpint(press_case(s), ==, MD_REFUSED);
    // No events for any of these changes. A negative probe and a final
    // dispatch both need independent, live checks.
    gboolean *changes[] = {&moved, &duplicate, &replaced, &detached, &focus_lost, &changed, &race, &role_changed};
    for (guint i = 0; i < G_N_ELEMENTS(changes); ++i) {
        arm(s);
        *changes[i] = TRUE;
        scans = 0;
        g_assert_cmpint(probe_case(s, "changed"), <, 0);
        *changes[i] = FALSE;
        g_assert_cmpint(press_case(s), ==, MD_REFUSED);
        arm(s);
        *changes[i] = TRUE;
        scans = 0;
        g_assert_cmpint(press_case(s), <, 0);
        *changes[i] = FALSE;
    }
    arm(s);
    pending = MD_CANCELLED;
    g_assert_cmpint(press_case(s), ==, MD_CANCELLED);
    pending = 0;
    arm(s);
    s->deadline = 0;
    g_assert_cmpint(press_case(s), ==, MD_TIMEOUT);
    s->deadline = G_MAXINT64;
    arm(s);
    ++s->generation;
    g_assert_cmpint(press_case(s), ==, MD_STALE);
    --s->generation;
    g_assert_cmpint(sends, ==, 0);
    g_assert_cmpint(press_case(s), ==, MD_OK);
    focus_event(&f, SPI "Event.Object", "TextChanged", "/outside", NULL);
    g_assert_false(f.hinted);
    // Even a matching value cannot rescue a missing notification.
    changed = TRUE;
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_TIMEOUT);
    g_assert_cmpint(sends, ==, 1);
    focus_event(&f, SPI "Event.Object", "TextChanged", "/field", NULL);
    g_assert_true(f.hinted);
    moved = TRUE;
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_STALE);
    g_assert_cmpint(press_case(s), ==, MD_STALE);
    g_assert_cmpint(sends, ==, 1);
    moved = FALSE;
    const char *watch[] = {"/field", "/doc", "/window", NULL};
    f.validating = watch;
    focus_event(&f, SPI "Event.Object", "TextChanged", "/outside", NULL);
    g_assert_false(f.invalidated);
    focus_event(&f, SPI "Event.Object", "StateChanged", "/outside", NULL);
    g_assert_true(f.invalidated);
    f.invalidated = FALSE;
    focus_event(&f, SPI "Event.Object", "ChildrenChanged", "/doc", NULL);
    g_assert_true(f.invalidated);
    f.validating = NULL;
    g_autoptr(GVariant) removed = g_variant_ref_sink(g_variant_new("((so))", ":1.2", "/field"));
    focus_event(&f, SPI "Cache", "RemoveAccessible", "/cache", removed);
    g_assert_true(f.lost);
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_STALE);
    clear_focus(&f);

    // Simulate a different session after Enter. An unrelated field in
    // another dialog cannot replace the one that passed the first probe.
    f = (WebFocus){.target = g_strdup("/field"), .document = g_strdup("/doc"),
                   .name = g_strdup("Reference"), .generation = 4, .sent = TRUE,
                   .change = OPEN_MODAL, .hinted = TRUE};
    modal = TRUE;
    wrong_modal = TRUE;
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_REFUSED);
    wrong_modal = FALSE;
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_OK);
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_OK);
    g_assert_cmpstr(f.verified_modal, ==, "/dialog");
    g_assert_cmpstr(f.verified[0], ==, "/second");
    modal = FALSE;
    moved = TRUE;
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_STALE);
    g_strfreev(f.verified);
    g_free(f.verified_modal);
    g_free(f.verified_value);
    clear_focus(&f);

    f = (WebFocus){.target = g_strdup("/second"), .document = g_strdup("/doc"),
                   .name = g_strdup("Reference"), .generation = 4, .sent = TRUE,
                   .page = g_strdup("/field"), .dialog = g_strdup("/dialog"),
                   .change = CLOSE_MODAL, .hinted = TRUE};
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_STALE);
    moved = FALSE;
    g_assert_cmpint(probe_case(s, "changed"), ==, MD_OK);
    g_assert_cmpstr(f.verified[0], ==, "/field");
    g_strfreev(f.verified);
    g_free(f.verified_value);
    g_free(f.page);
    clear_focus(&f);
    g_print("focused Firefox controls passed\n");
}
int x_pixels(md_session *s, int a, int b, int c, int d, const char *value) {
    g_assert_not_reached();
}
