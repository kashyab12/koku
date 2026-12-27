// Append to the staged adapter. Virtual monotonic clock, absolute wakeups.
#include <assert.h>
static gint64 now;
static int mode;
static gint64 clock_us(void) { return now; }
static int scripted(md_session *s, gint64 due) {
    assert(due > now && due <= s->deadline);
    if (due-now > 60000 && (mode == 1 || (mode == 2 && activity.count <= 3))) {
        now += 60000;
        assert(now < due);
        touch(&activity, now);
    } else now = due;
    return MD_OK;
}
static gboolean interrupt(gpointer data) {
    md_session *s = data;
    if (mode == 3) md_cancel(s);
    else {
        g_autoptr(GVariant) params = g_variant_ref_sink(g_variant_new("((so))", s->owner, "/doc"));
        event(NULL, s->owner, ROOT, SPI "Cache", "RemoveAccessible", params, s);
    }
    return G_SOURCE_REMOVE;
}
int main(void) {
    WebFocus f = {.document = "/doc"};
    md_session s = {.web=&f, .deadline=500000, .owner=":1.2"};
    Turn t = {0};
    assert(schedule_read(&s,&activity,&t,TRUE,clock_us,scripted)==MD_OK);
    assert(!t.wakes && !strcmp(t.decision,"silent"));
    touch(&activity,0);
    assert(schedule_read(&s,&activity,&t,FALSE,clock_us,scripted)==MD_OK);
    assert(!t.wakes && !strcmp(t.decision,"control"));
    mode=2;
    assert(schedule_read(&s,&activity,&t,TRUE,clock_us,scripted)==MD_OK);
    assert(t.wakes==4 && t.last==4 && t.cost==300000 && !strcmp(t.decision,"quiet"));
    mode=1;
    now=0;
    activity=(Activity){0};
    touch(&activity,0);
    t=(Turn){0};
    assert(schedule_read(&s,&activity,&t,TRUE,clock_us,scripted)==MD_OK);
    assert(t.cost==400000 && !strcmp(t.decision,"cap"));
    now=0;
    activity=(Activity){0};
    touch(&activity,0);
    s.deadline=21000;
    mode=0;
    assert(schedule_read(&s,&activity,&t,TRUE,clock_us,scripted)==MD_TIMEOUT);
    assert(now==21000);
    s.context=g_main_context_new();
    for (mode=3; mode<=4; ++mode) {
        s.cancel=g_cancellable_new();
        GSource *source=g_idle_source_new();
        g_source_set_callback(source,interrupt,&s,NULL);
        g_source_attach(source,s.context);
        s.deadline=g_get_monotonic_time()+500000;
        touch(&activity,g_get_monotonic_time());
        t=(Turn){0};
        assert(schedule_read(&s,&activity,&t,TRUE,g_get_monotonic_time,pump_events)
               ==(mode==3 ? MD_CANCELLED : MD_STALE));
        assert(t.wakes==1 && !strcmp(t.decision,"guard"));
        g_source_unref(source);
        g_object_unref(s.cancel);
    }
    assert(s.lost && f.lost && g_hash_table_contains(f.retired,"/doc"));
    g_hash_table_unref(f.retired);
    g_main_context_unref(s.context);
    puts("silent control delayed burst churn deadline cancellation removal passed");
}
