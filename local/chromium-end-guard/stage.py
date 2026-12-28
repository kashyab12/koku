"""Stage only the isolated cold fixture over the pinned driver."""
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
out = Path(sys.argv[1])
subprocess.run([sys.executable, "-B", "local/chromium-bind-reliability/stage.py", out], check=True)
worker = "engine/worker.cpp"
driver = "platform/linux/driver.c"
x11 = "platform/linux/x11.c"


def patch(file, old, new):
    path = out/file
    s = path.read_text()
    assert s.count(old) == 1, old
    path.write_text(s.replace(old, new))


patch("local/chromium-matrix/trials.sh",
      "cold:3467 early:3467 early:6218 cold:6218 wrong:7342 cancel:8631",
      "cold:3467 cold:6218 cold:3705 cold:5826")
patch(worker, "namespace {", '''extern "C" {
void start_note(uint64_t);
void mark_phase(const char *);
void finish_note(void);
}
namespace {''')
for old, mark in [('const auto pre = budget', 'start_note(s.generation)'),
                  ('const auto post = budget', 'mark_phase("post")'),
                  ('const auto identity = mw_validate()', 'mark_phase("identity")'),
                  ('std::fprintf(stderr, "MW_SEND=', 'finish_note()')]:
    patch(worker, old, mark+';\n        '+old)
patch(driver, 'static void event(', (here/'trace.c').read_text()+'\nstatic void event(')
patch(driver, '    if ((s->transitions ||', '''    remember(s,path,signal,params);
    if ((s->transitions ||''')
patch(driver, '            q->hit = g_strdup(path);\n            q->state = state;', '''            if (note.requested && !strcmp(note.phase,"pre")) {
                for (unsigned i=0;i<note.depth;++i) g_free(note.chain[i]);
                note.depth = depth+1;
                for (int i=0;i<depth;++i) note.chain[i]=g_strdup(note.stack[i]);
                note.chain[depth]=g_strdup(path);
            }
            q->hit = g_strdup(path);
            q->state = state;''')
patch(driver, '        r = walk(s, q, nested', '''        note.stack[depth] = (char *)path;
        r = walk(s, q, nested''')
patch(driver, '        s->focus_generation = q.observed;', '''        s->focus_generation = q.observed;
        if (note.requested && !strcmp(note.phase,"pre")) note.validated=q.observed;''')
patch(driver, '        if (i == 63)\n            return MD_STALE;', '''        if (i == 63)
            return fail_guard("drain",MD_STALE);''')
patch(driver, '    if (s->lost)\n        return MD_STALE;', '''    if (s->lost)
        return fail_guard("owner",MD_STALE);''')
patch(driver, 'return gen && gen != s->generation ? MD_STALE : MD_OK;',
      'return gen && gen != s->generation ? fail_guard("generation",MD_STALE) : MD_OK;')
patch(driver, '    if (!gen)\n        return MD_STALE;', '''    mark_phase("entry");
    note.entry=s ? s->generation : 0;
    if (!gen)
        return fail_guard("zero",MD_STALE);''')
patch(driver, '    return top(s, CURRENT, foreground, NULL);', '''    if (gen) mark_phase("top");
    return top(s, CURRENT, foreground, NULL);''')
patch(driver, '        r = guard(s, gen);\n        return r == MD_OK ? x_send', '''        mark_phase("before-x");
        r = guard(s, gen);
        return r == MD_OK ? x_send''')
patch(x11, '    return checked(x, xcb_send_event_checked', '''    extern void mark_emit(void);
    mark_emit();
    return checked(x, xcb_send_event_checked''')
patch(x11, '    int r = guard(s, gen);', '''    extern void mark_phase(const char *);
    mark_phase("key");
    int r = guard(s, gen);''')
patch("local/desktop-matrix/tasks.py", '    row["spans"] = ', r'''    row["guard"] = [line.decode() for line in log.splitlines()
                    if line.startswith((b"GUARD ",b"CHANGE "))]
    row["spans"] = ''')
patch(driver, '    return gen && gen != s->generation', '''    if (gen) note.compared=s->generation;
    return gen && gen != s->generation''')
patch(x11, '    int r = x_validate(s, TRUE);\n    if (r != MD_OK)\n        return r;\n    XTarget *x = s->x;', '''    extern void mark_phase(const char *);
    mark_phase("x-validate");
    int r = x_validate(s, TRUE);
    if (r != MD_OK)
        return r;
    XTarget *x = s->x;''')

if sys.argv[2:] == ["detail"]:
    from detail import extend
    extend(patch, driver, worker)
else:
    assert len(sys.argv) == 2
