static void decide(const char *text) {
    g_autofree char *file = g_build_filename(g_get_home_dir(), "decision", NULL);
    g_assert_true(g_file_set_contents(file, text, -1, NULL));
}
static int key(md_session *s, const char *value) {
    return md_send(s, s->generation, MD_KEY, NULL, NULL, value, 0, 0, 0, 0);
}
static int read_case(md_session *s, const char *text) {
    return md_probe(s, "focused-textbox", "Reference", text);
}
static void arm(md_session *s) {
    g_assert_cmpint(read_case(s, "initial"), ==, MD_OK);
    g_assert_cmpint(read_case(s, "changed"), ==, MD_UNMET);
}
int main(void) {
    WebFocus f = {.target = g_strdup("/field"), .document = g_strdup("/doc"),
                  .name = g_strdup("Reference"), .generation = 4, .role = ATSPI_ROLE_ENTRY,
                  .value = g_compute_checksum_for_string(G_CHECKSUM_SHA256, "initial", -1)};
    f.chain = g_strsplit("/field /doc /window", " ", -1);
    md_session session = {.web = &f, .owner = ":1.2", .window = "/window",
                          .single_window = TRUE, .generation = 4, .deadline = G_MAXINT64};
    md_session *s = &session;
    const char *valid = "End 4 :1.2 - /field /doc /window";
    arm(s);
    g_assert_cmpint(key(s, "End"), ==, MD_REFUSED);
    const char *invalid[] = {"End 3 :1.2 - /field /doc /window",
                             "End 4 :1.3 - /field /doc /window",
                             "End 4 :1.2 - /field /other /window",
                             "End 4 :1.2 - /field /doc /else"};
    for (guint i = 0; i < G_N_ELEMENTS(invalid); ++i) {
        arm(s);
        decide(invalid[i]);
        g_assert_cmpint(key(s, "End"), ==, MD_REFUSED);
    }
    gboolean *silent[] = {&moved, &duplicate, &replaced, &detached, &changed, &focus_lost,
                           &role_changed, &race};
    for (guint i = 0; i < G_N_ELEMENTS(silent); ++i) {
        arm(s);
        decide(valid);
        scans = 0;
        *silent[i] = TRUE;
        g_assert_cmpint(key(s, "End"), <, 0);
        *silent[i] = FALSE;
        g_assert_false(approved(s, "End"));
    }
    arm(s);
    decide(valid);
    pending = MD_CANCELLED;
    g_assert_cmpint(key(s, "End"), ==, MD_CANCELLED);
    pending = 0;
    g_assert_cmpint(sends, ==, 0);
    arm(s);
    decide(valid);
    g_assert_cmpint(key(s, "End"), ==, MD_OK);
    changed = TRUE;
    g_assert_cmpint(read_case(s, "changed"), ==, MD_TIMEOUT);
    g_assert_cmpint(key(s, "End"), <, 0);
    g_assert_cmpint(sends, ==, 1);

    // Separate fixture immediately after Enter. No step reuses the field.
    f.page = g_strdup(f.target);
    f.change = OPEN_MODAL;
    f.step = 3;
    f.hinted = TRUE;
    g_assert_cmpint(read_case(s, "changed"), ==, MD_STALE);
    g_autoptr(GVariant) removed = g_variant_ref_sink(g_variant_new("((so))", ":1.2", "/field"));
    focus_event(&f, SPI "Cache", "RemoveAccessible", "/cache", removed);
    g_assert_false(f.lost);
    modal = TRUE;
    wrong_modal = TRUE;
    g_assert_cmpint(read_case(s, "changed"), ==, MD_REFUSED);
    wrong_modal = FALSE;
    replaced = TRUE;
    g_assert_cmpint(read_case(s, "changed"), ==, MD_STALE);
    replaced = FALSE;
    g_assert_cmpint(read_case(s, "changed"), ==, MD_OK);
    g_assert_cmpstr(f.verified_modal, ==, "/dialog");
    clear_focus(&f);
    f.chain = g_strdupv(f.verified);
    f.dialog = g_strdup("/dialog");
    f.target = g_strdup("/second");
    f.document = g_strdup("/doc");
    f.name = g_strdup("Reference");
    f.generation = s->generation;
    f.role = ATSPI_ROLE_ENTRY;
    f.value = g_strdup(f.verified_value);
    g_assert_cmpint(read_case(s, "changed"), ==, MD_OK);
    g_assert_cmpint(read_case(s, "other"), ==, MD_UNMET);
    decide("y 5 :1.2 /foreign /second /dialog /doc /window");
    g_assert_cmpint(key(s, "y"), ==, MD_REFUSED);
    g_assert_cmpint(sends, ==, 1);
    g_autoptr(GVariant) nav = g_variant_ref_sink(g_variant_new("((so))", ":1.2", "/doc"));
    focus_event(&f, SPI "Cache", "RemoveAccessible", "/cache", nav);
    g_assert_true(f.lost);
    g_assert_cmpint(read_case(s, "changed"), ==, MD_STALE);
    g_print("dispatch, missed events, revocation, modal, navigation and cancel passed\n");
}
int x_pixels(md_session *s, int a, int b, int c, int d, const char *value) {
    g_assert_not_reached();
}
