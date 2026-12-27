// Use the same client, XID, PID and title. Only the lifetime differs.
#define main fixture_main
#include "windows.c"
#undef main
int main(void) {
    assert(getuid() == 65534);
    int pid = getpid();
    host = x_prepare(pid);
    assert(host);
    host->title = intern("_NET_WM_NAME");
    host->utf8 = intern("UTF8_STRING");
    host->pid = intern("_NET_WM_PID");
    xcb_window_t w = create(host->root, "target", pid);
    XTarget *selected = x_select(x_prepare(pid), "target", TRUE);
    assert(selected && selected->id == w);
    remove_window(w);
    assert(checked(host, xcb_create_window_checked(host->c, XCB_COPY_FROM_PARENT, w, host->root,
        0, 0, 16, 16, 0, XCB_WINDOW_CLASS_INPUT_OUTPUT, XCB_COPY_FROM_PARENT, 0, NULL)));
    name_window(w, "target");
    assert(checked(host, xcb_change_property_checked(host->c, XCB_PROP_MODE_REPLACE, w,
        host->pid, XCB_ATOM_CARDINAL, 32, 1, &pid)));
    assert(checked(host, xcb_map_window_checked(host->c, w)));
    assert(matches(selected, w, "target"));
    assert(!x_finish(selected, "target", TRUE));
    remove_window(w);
    x_close(host);
    puts("OBS same XID replacement refused before publication");
    return 0;
}
