#pragma once
#include "md_driver.h"
#include <gio/gio.h>

typedef struct WindowGraph WindowGraph;
typedef struct PathPlan PathPlan;
typedef struct XTarget XTarget;
struct md_session {
    GDBusConnection *bus;
    GCancellable *cancel;
    GMainContext *context;
    guint subscription, owner_watch;
    gboolean lost;
    char *owner, *window, *title;
    char *parent, *parent_title, *toggle_path;
    int toggle_phase;
    gboolean web_modal;
    char *dialog_path, *focus_path;
    uint64_t focus_generation;
    uint64_t generation;
    uint32_t flags;
    gint64 deadline;
    XTarget *x;
    // The opt-in graph retains a caller selector and digests, never editable text.
    gboolean pipeline, single_window, track_layout, role_hints, transitions;
    GHashTable *edges;
    PathPlan *paths;
    WindowGraph *graph;
    char *changed_path;
    gint64 changed_at, bounds_at, burst_at;
};

XTarget *x_bind(int32_t pid, const char *title);
void x_close(XTarget *x);
int x_validate(md_session *s, gboolean foreground);
int begin_read(md_session *s, uint64_t gen, gboolean foreground);
int x_send(md_session *s, uint64_t gen, int op, const char *value, int a, int b, int c, int d);
int guard(md_session *s, uint64_t generation);
int x_pixels(md_session *s, int x, int y, int w, int h, const char *expected);
