// Only in the guest's private Xvfb. No input.
#include <xcb/xcb.h>
static xcb_query_tree_cookie_t observe_tree(xcb_connection_t *, xcb_window_t);
#define xcb_query_tree observe_tree
#include "x11.c"
#undef xcb_query_tree
#include <assert.h>
#include <stdio.h>
#include <unistd.h>

static XTarget *host;
static void name_window(xcb_window_t w, const char *name) {
    assert(checked(host, xcb_change_property_checked(host->c, XCB_PROP_MODE_REPLACE, w,
        host->title, host->utf8, 8, strlen(name), name)));
}
static xcb_window_t create(xcb_window_t parent, const char *name, uint32_t pid) {
    xcb_window_t w = xcb_generate_id(host->c);
    assert(checked(host, xcb_create_window_checked(host->c, XCB_COPY_FROM_PARENT, w, parent,
        0, 0, 16, 16, 0, XCB_WINDOW_CLASS_INPUT_OUTPUT, XCB_COPY_FROM_PARENT, 0, NULL)));
    name_window(w, name);
    assert(checked(host, xcb_change_property_checked(host->c, XCB_PROP_MODE_REPLACE, w,
        host->pid, XCB_ATOM_CARDINAL, 32, 1, &pid)));
    assert(checked(host, xcb_map_window_checked(host->c, w)));
    return w;
}
static void remove_window(xcb_window_t w) {
    assert(checked(host, xcb_destroy_window_checked(host->c, w)));
}
static xcb_atom_t intern(const char *name) {
    g_autofree xcb_intern_atom_reply_t *r =
        xcb_intern_atom_reply(host->c, xcb_intern_atom(host->c, FALSE, strlen(name), name), NULL);
    assert(r);
    return r->atom;
}
// Inject only before the second root query. Synchronize on the checked subscription.
static xcb_window_t watched, injected;
static unsigned roots;
static xcb_query_tree_cookie_t observe_tree(xcb_connection_t *c, xcb_window_t w) {
    if (watched && w == host->root && ++roots == 2) {
        g_autofree xcb_get_window_attributes_reply_t *a =
            xcb_get_window_attributes_reply(c, xcb_get_window_attributes(c, watched), NULL);
        assert(a && (a->your_event_mask & XCB_EVENT_MASK_STRUCTURE_NOTIFY));
        injected = create(host->root, "target", getpid());
    }
    return xcb_query_tree(c, w);
}
int main(void) {
    assert(getuid() == 65534);
    int pid = getpid();
    host = x_prepare(pid);
    assert(host);
    host->title = intern("_NET_WM_NAME");
    host->utf8 = intern("UTF8_STRING");
    host->pid = intern("_NET_WM_PID");
    for (int batch = 0; batch <= 1; ++batch) {
        xcb_window_t w = create(host->root, "target", pid);
        for (int i = 0; i < 33; i++)
            create(host->root, "other", pid);
        xcb_window_t parent = create(host->root, "parent", pid);
        XTarget *pending = x_prepare(pid);
        xcb_window_t duplicate = create(parent, "target", pid);
        assert(!x_bind(pending, "target", batch));
        remove_window(duplicate);
        pending = x_prepare(pid);
        name_window(w, "changed");
        assert(!x_bind(pending, "target", batch));
        name_window(w, "target");
        xcb_window_t spoof = create(parent, "spoof", pid + 1);
        assert(!x_bind(x_prepare(pid + 1), "spoof", batch));
        remove_window(spoof);
        if (batch) {
            watched = w;
            assert(!x_bind(x_prepare(pid), "target", TRUE));
            assert(roots == 2 && injected);
            remove_window(injected);
            watched = XCB_NONE;
            puts("OBS post-subscription competitor refused");
        }
        md_session s = {.title = "target", .x = x_bind(x_prepare(pid), "target", batch)};
        assert(s.x && s.x->id == w && x_validate(&s, FALSE) == MD_OK);
        remove_window(w);
        xcb_window_t replacement = create(host->root, "target", pid);
        assert(x_validate(&s, FALSE) == MD_STALE);
        assert(s.x->dead);
        x_close(s.x);
        remove_window(replacement);
        remove_window(parent);
        printf("OBS batch=%d duplicate, rename, XRes spoof, unique, destroy and replacement passed\n", batch);
    }
    x_close(host);
}
