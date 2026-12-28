// Private, single-worker, one-open fixture. No window data survive startup.
#include <stdio.h>
#include <unistd.h>
static GDBusConnection *open_bus(void);
static GDBusConnection *prepared;
static gboolean early;
static struct span {
    const char *name;
    gint64 start, duration;
    int result;
} trace[512];
static unsigned count;
static void record(const char *name, gint64 start, int result) {
    if (count < G_N_ELEMENTS(trace))
        trace[count] = (struct span){name, start, g_get_monotonic_time()-start, result};
    count++;
}
__attribute__((destructor)) static void dump(void) {
    for (unsigned i=0; i<MIN(count,G_N_ELEMENTS(trace)); ++i)
        fprintf(stderr,"SPAN %s %ld %ld %d\n", trace[i].name, (long)trace[i].start,
                (long)trace[i].duration, trace[i].result);
    fprintf(stderr,"COUNT %u\n",count);
    if (prepared) {
        g_dbus_connection_close_sync(prepared,NULL,NULL);
        g_clear_object(&prepared);
    }
}
static GDBusConnection *transport(void) {
    gint64 t=g_get_monotonic_time();
    GDBusConnection *bus=open_bus();
    record("transport",t,bus!=NULL);
    return bus;
}
__attribute__((visibility("hidden"))) void fixture_start(void) {
    early = strcmp(g_getenv("ARM"), "cold") != 0;
    if (early) prepared=transport();
    int fd=atoi(g_getenv("READY_FD"));
    if (write(fd,"R",1)!=1) abort();
    close(fd);
}
static GDBusConnection *consume(void) {
    if (!early) return transport();
    if (!prepared || g_dbus_connection_is_closed(prepared)) return NULL;
    return g_steal_pointer(&prepared);
}
