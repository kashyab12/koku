// Disposable Xvfb fixture teardown only. Ask Openbox to close the exact
// active client whose identity the observer just checked.
#include <xcb/xcb.h>
#include <stdlib.h>
#include <string.h>

static xcb_atom_t atom(xcb_connection_t *c, const char *name) {
    xcb_intern_atom_reply_t *reply =
        xcb_intern_atom_reply(c, xcb_intern_atom(c, 1, strlen(name), name), NULL);
    if (!reply || !reply->atom)
        exit(2);
    xcb_atom_t id = reply->atom;
    free(reply);
    return id;
}

int main(int argc, char **argv) {
    if (argc != 2)
        return 2;
    xcb_window_t window = strtoul(argv[1], NULL, 0);
    xcb_connection_t *c = xcb_connect(NULL, NULL);
    if (!window || xcb_connection_has_error(c))
        return 2;
    xcb_window_t root = xcb_setup_roots_iterator(xcb_get_setup(c)).data->root;
    xcb_get_property_reply_t *active = xcb_get_property_reply(c,
        xcb_get_property(c, 0, root, atom(c, "_NET_ACTIVE_WINDOW"), XCB_ATOM_WINDOW, 0, 1), NULL);
    if (!active || xcb_get_property_value_length(active) != 4 ||
        *(xcb_window_t *)xcb_get_property_value(active) != window)
        return 2;
    free(active);
    xcb_client_message_event_t event = {.response_type = XCB_CLIENT_MESSAGE, .format = 32,
                                        .window = window, .type = atom(c, "_NET_CLOSE_WINDOW")};
    event.data.data32[1] = 2;
    xcb_generic_error_t *error = xcb_request_check(c, xcb_send_event_checked(c, 0, root,
        XCB_EVENT_MASK_SUBSTRUCTURE_REDIRECT | XCB_EVENT_MASK_SUBSTRUCTURE_NOTIFY,
        (const char *)&event));
    int failed = error != NULL || xcb_connection_has_error(c);
    free(error);
    xcb_disconnect(c);
    return failed;
}
