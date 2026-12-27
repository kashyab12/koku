static void scenario(const char *what, const char *signals, const char *sets, int want) {
    events = signals;
    samples = sets;
    waits = reads = sends = 0;
    modal = changed = TRUE;
    WebFocus f = {.target = "/field", .page = "/field", .document = "/doc", .sent = TRUE,
                  .name = "Reference", .generation = 4, .change = OPEN_MODAL, .trace = TRUE};
    f.chain = g_strsplit("/field /doc /window", " ", -1);
    md_session session = {.web = &f, .owner = ":1.2", .window = "/window",
                          .single_window = TRUE, .generation = 5,
                          .deadline = g_get_monotonic_time() + 5000000};
    gint64 deadline = session.deadline;
    int result = md_probe(&session, "focused-textbox", "Reference", "changed");
    g_assert_cmpint(result, ==, want);
    g_assert_cmpint(session.deadline, ==, deadline);
    g_assert_cmpint(sends, ==, 0);
    g_assert_cmpstr(events, ==, "");
    g_assert_cmpstr(samples, ==, "");
    g_assert_cmpint(f.verified != NULL, ==, want == MD_OK);
    g_print("PASS %s waits=%d reads=%d status=%d sends=%d\n", what, waits, reads, result, sends);
    g_strfreev(f.chain);
    g_strfreev(f.verified);
    g_free(f.verified_modal);
    g_free(f.verified_value);
}
int main(void) {
    scenario("late focus", "HH", "MBB", MD_OK);
    scenario("empty then attached", "PHPP", "EMBB", MD_OK);
    scenario("signal during read", "H", "RBB", MD_OK);
    scenario("missing first signal", "T", "", MD_TIMEOUT);
    scenario("missing second signal", "HT", "M", MD_TIMEOUT);
    scenario("cancellation", "HC", "E", MD_CANCELLED);
    scenario("lost document", "HD", "M", MD_STALE);
    scenario("retired page", "H", "F", MD_STALE);
    scenario("swapped modal", "HH", "MS", MD_STALE);
    scenario("disappeared modal", "HP", "ME", MD_STALE);
    scenario("changed on confirmation", "H", "BS", MD_STALE);
    wrong_modal = TRUE;
    scenario("false modal", "H", "M", MD_REFUSED);
    wrong_modal = FALSE;
    detached = TRUE;
    scenario("detached", "H", "M", MD_STALE);
    detached = FALSE;
    focus_lost = TRUE;
    scenario("focus contradiction", "H", "B", MD_REFUSED);
    focus_lost = FALSE;
    scenario("storm", "HHHHHHHHHHHHHHHH", "EEEEEEEEEEEEEEEE", MD_TIMEOUT);
}
int x_pixels(md_session *s, int a, int b, int c, int d, const char *value) {
    g_assert_not_reached();
}
