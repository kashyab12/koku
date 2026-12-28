// Single fixture worker. Retain the earliest events even after the span buffer fills.
static struct {
    uint64_t requested, entry, validated, compared;
    const char *phase, *failed;
    unsigned count, emitted, depth;
    char *stack[49], *chain[49];
    struct change {
        uint64_t generation;
        char *path;
        char signal[64], detail[64];
        const char *phase;
        int flag;
    } changes[16];
} note;
void mark_phase(const char *phase) { note.phase = phase; }
void mark_emit(void) { ++note.emitted; }
void start_note(uint64_t gen) {
    memset(&note, 0, sizeof note);
    note.requested = gen;
    mark_phase("pre");
}
static void remember(md_session *s, const char *path, const char *signal, GVariant *params) {
    if (!note.requested || note.count++ >= G_N_ELEMENTS(note.changes)) return;
    struct change *e = &note.changes[note.count-1];
    e->phase = note.phase;
    e->generation = s->generation;
    e->path = g_strdup(path);
    g_strlcpy(e->signal, signal, sizeof e->signal);
    if (g_variant_is_of_type(params, G_VARIANT_TYPE("(siiva{sv})"))) {
        const char *detail;
        g_variant_get_child(params, 0, "&s", &detail);
        g_variant_get_child(params, 1, "i", &e->flag);
        if (*detail && strspn(detail,"abcdefghijklmnopqrstuvwxyz-:") == strlen(detail))
            g_strlcpy(e->detail,detail,sizeof e->detail);
    }
}
static int fail_guard(const char *why, int code) {
    if (!note.failed) note.failed = why;
    return code;
}
void finish_note(void) {
    fprintf(stderr,"GUARD %lu %lu %lu %lu %u %s %s %u %u\n",note.requested,note.validated,
            note.entry,note.compared,note.depth,note.phase,note.failed ?: "-",note.emitted,note.count);
    for (unsigned i=0; i<MIN(note.count,G_N_ELEMENTS(note.changes)); ++i) {
        struct change *e = &note.changes[i];
        unsigned distance=0;
        while (distance<note.depth && strcmp(e->path,note.chain[note.depth-1-distance]))
            ++distance;
        fprintf(stderr,"CHANGE %lu %s %s %s %d %d\n",e->generation,e->phase,e->signal,
                *e->detail ? e->detail : "-",e->flag,distance==note.depth ? -1 : (int)distance);
        g_free(e->path);
    }
    for (unsigned i=0;i<note.depth;++i) g_free(note.chain[i]);
    note.requested = 0;
}
