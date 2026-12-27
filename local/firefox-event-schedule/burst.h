// Private worker only. Every callback contributes, even without a generation change.
typedef struct {
    gint64 last, gap;
    guint count;
} Activity;

static void touch(Activity *a, gint64 now) {
    gint64 gap = now - a->last;
    a->gap = !a->count || gap > 200000 ? 0 : MAX(a->gap, gap);
    a->last = now;
    ++a->count;
}

typedef struct {
    guint key, first, last, wakes;
    gint64 age, span, cost;
    const char *phase, *decision;
    int result;
} Turn;

typedef int (*Pump)(md_session *, gint64);
static int schedule_read(md_session *s, Activity *a, Turn *t, gboolean enabled,
                         gint64 (*clock_us)(void), Pump pump) {
    gint64 start_us = clock_us();
    gint64 cap = MIN(s->deadline, start_us + 400000);
    t->first = a->count;
    t->age = a->count ? start_us - a->last : -1;
    t->result = MD_OK;
    for (;;) {
        gint64 now = clock_us();
        t->span = CLAMP(2 * a->gap, 100000, 200000);
        gint64 due = a->last + t->span;
        if (!enabled || !a->count) {
            t->decision = enabled ? "silent" : "control";
            break;
        }
        if (now >= s->deadline) {
            t->decision = "deadline";
            t->result = MD_TIMEOUT;
            break;
        }
        if (now >= due || now >= cap) {
            t->decision = now >= due ? "quiet" : "cap";
            break;
        }
        ++t->wakes;
        t->result = pump(s, MIN(due, cap));
        if (t->result != MD_OK) {
            t->decision = "guard";
            break;
        }
    }
    t->last = a->count;
    t->cost = clock_us() - start_us;
    return t->result;
}
