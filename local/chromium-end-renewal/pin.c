// One generated window, one worker lifetime. Capture only the initial
// End context. Do not export object paths or alter the TREE encoding.
typedef struct {
    char *field, *list;
    unsigned refs, lists, focused;
} Sample;
static Sample sample;
static char *owner_pin, *window_pin, *field_pin, *list_pin;
static XTarget *target_pin;
static int finished_end;
static void collect(const char *role, const char *name, const char *path,
                    gboolean web, uint64_t state) {
    if (!strcmp(role,"textbox")) {
        if (HAS(state,FOCUSED)) ++sample.focused;
        if (!strcmp(name,"Reference")) {
            ++sample.refs;
            if (web && HAS(state,FOCUSED) && HAS(state,EDITABLE) &&
                HAS(state,ENABLED) && HAS(state,SENSITIVE) && !sample.field)
                sample.field = g_strdup(path);
        }
    }
    if (!strcmp(role,"list") && !strcmp(name,"Orders")) {
        ++sample.lists;
        if (web && !sample.list) sample.list = g_strdup(path);
    }
}
static int check_pin(md_session *s, gboolean tree) {
    if (!sample.field || !sample.list || sample.refs!=1 || sample.lists!=1 ||
        sample.focused!=1 || !s->x || s->lost) return MD_REFUSED;
    if (!field_pin && tree) {
        owner_pin = g_strdup(s->owner);
        window_pin = g_strdup(s->window);
        field_pin = g_strdup(sample.field);
        list_pin = g_strdup(sample.list);
        target_pin = s->x;
    }
    return target_pin==s->x && !g_strcmp0(owner_pin,s->owner) &&
           !g_strcmp0(window_pin,s->window) && !g_strcmp0(field_pin,sample.field) &&
           !g_strcmp0(list_pin,sample.list) ? MD_OK : MD_REFUSED;
}
