static const char *events, *samples;
static int waits, reads;
static void notify(md_session *s, const char *kind) {
    ++s->generation;
    focus_event(s->web, SPI "Event.Object", kind, "/second", NULL);
}
static int next_event(md_session *s, uint64_t after, uint32_t ms, uint64_t *current) {
    ++waits;
    g_assert_cmpuint(ms, <=, 5000);
    if (s->generation == after) {
        g_assert_true(*events != 0);
        switch (*events++) {
        case 'T': return MD_TIMEOUT;
        case 'C': return MD_CANCELLED;
        case 'D': s->web->lost = TRUE; break;
        case 'H': notify(s, "StateChanged"); break;
        case 'P': notify(s, "ChildrenChanged"); break;
        default: g_assert_not_reached();
        }
    }
    *current = s->generation;
    return MD_OK;
}
static GVariant *sample_set(md_session *s) {
    ++reads;
    g_assert_true(*samples != 0);
    switch (*samples++) {
    case 'R': notify(s, "StateChanged"); return rows(NULL, FALSE);
    case 'E': return rows(NULL, FALSE);
    case 'M': return rows("/dialog", FALSE);
    case 'S': return rows("/other", TRUE);
    case 'F': return rows("/field", FALSE);
    case 'B': return matches();
    default: g_assert_not_reached();
    }
}
