"""Optional richer tracing on a second, independently scheduled cohort."""
from pathlib import Path


def extend(patch, driver, worker):
    patch("local/chromium-matrix/trials.sh", "cold:3467 cold:6218 cold:3705 cold:5826",
          "cold:4612 cold:7531 cold:8124 cold:2649")
    patch(driver, "    unsigned count, emitted, depth;", """    unsigned count, emitted, depth, used;
    struct vertex {
        char *path;
        guint32 role;
        int web, showing;
    } seen[256];""")
    patch(driver, '        int flag;', '        int flag, window, root;')
    patch(driver, '    e->phase = note.phase;', '''    e->window = !g_strcmp0(s->window,path);
    e->root = !strcmp(path,ROOT);
    e->phase = note.phase;''')
    patch(driver, '        gboolean repair = FALSE;', '''        if (note.requested && !strcmp(note.phase,"pre") && note.used<G_N_ELEMENTS(note.seen)) {
            note.seen[note.used++] = (struct vertex){g_strdup(path),id,web,!!HAS(state,SHOWING)};
        }
        gboolean repair = FALSE;''')
    patch(driver, '        g_free(e->path);', r'''        int role=-1, web=-1, showing=-1;
        for (unsigned j=0;j<note.used;++j) {
            struct vertex *v=&note.seen[j];
            if (!strcmp(v->path,e->path)) {
                role=v->role; web=v->web; showing=v->showing;
            }
        }
        fprintf(stderr,"SOURCE %d %d %d %d %d\n",e->window,e->root,role,web,showing);
        g_free(e->path);''')
    patch(driver, '    note.requested = 0;', '''    for (unsigned i=0;i<note.used;++i) g_free(note.seen[i].path);
    note.requested = 0;''')
    patch("local/desktop-matrix/tasks.py", 'b"CHANGE "', 'b"CHANGE ",b"SOURCE "')
    patch(worker, '        start_note(s.generation);', '''        start_note(s.generation);
        struct Finish { ~Finish() { finish_note(); } } finish;''')
    patch(worker, '        finish_note();', '        if (sent == MD_OK) mark_phase("verify");')
