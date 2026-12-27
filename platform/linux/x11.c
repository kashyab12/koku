#include "internal.h"
#include <xcb/composite.h>
#include <xcb/res.h>
#include <xcb/xcb_keysyms.h>
#include <X11/keysym.h>
#include <string.h>

struct XTarget {
    xcb_connection_t *c;
    xcb_window_t root, id;
    xcb_atom_t title, utf8, pid;
    uint32_t process;
    gboolean capture, dead;
    uint16_t width, height;
};

static xcb_atom_t atom(XTarget *x, const char *name) {
    g_autofree xcb_intern_atom_reply_t *r =
        xcb_intern_atom_reply(x->c, xcb_intern_atom(x->c, TRUE, strlen(name), name), NULL);
    return r ? r->atom : 0;
}
static gboolean equal(XTarget *x, xcb_window_t w, xcb_atom_t prop, xcb_atom_t type,
                      const void *data, size_t n) {
    g_autofree xcb_get_property_reply_t *r = xcb_get_property_reply(
        x->c, xcb_get_property(x->c, FALSE, w, prop, type, 0, (n + 3) / 4), NULL);
    return r && !r->bytes_after && r->type == type &&
           (size_t)xcb_get_property_value_length(r) == n &&
           !memcmp(xcb_get_property_value(r), data, n);
}
// _NET_WM_PID is a hint. Require the server to corroborate the owning local client.
static gboolean owned(XTarget *x, xcb_window_t w, uint32_t *client) {
    xcb_res_client_id_spec_t spec = {w, XCB_RES_CLIENT_ID_MASK_LOCAL_CLIENT_PID};
    g_autofree xcb_res_query_client_ids_reply_t *r =
        xcb_res_query_client_ids_reply(x->c, xcb_res_query_client_ids(x->c, 1, &spec), NULL);
    if (!r || r->num_ids != 1)
        return FALSE;
    xcb_res_client_id_value_t *v = xcb_res_query_client_ids_ids_iterator(r).data;
    if (client)
        *client = v->spec.client;
    return xcb_res_client_id_value_value_length(v) == 1 &&
           *xcb_res_client_id_value_value(v) == x->process;
}
static gboolean matches(XTarget *x, xcb_window_t w, const char *title) {
    if (!equal(x, w, x->pid, XCB_ATOM_CARDINAL, &x->process, 4) ||
        !equal(x, w, x->title, x->utf8, title, strlen(title)))
        return FALSE;
    return owned(x, w, NULL);
}
static gboolean find(XTarget *x, xcb_window_t parent, const char *title, int depth, int *budget) {
    g_autofree xcb_query_tree_reply_t *tree =
        xcb_query_tree_reply(x->c, xcb_query_tree(x->c, parent), NULL);
    if (!tree || (*budget -= tree->children_len) < 0)
        return FALSE;
    xcb_window_t *children = xcb_query_tree_children(tree);
    for (int i = 0; i < tree->children_len; i++) {
        xcb_window_t w = children[i];
        if (matches(x, w, title)) {
            // GTK also names an unmapped group leader after the application.
            g_autofree xcb_get_window_attributes_reply_t *a =
                xcb_get_window_attributes_reply(x->c, xcb_get_window_attributes(x->c, w), NULL);
            if (!a)
                return FALSE;
            if (a->override_redirect || a->map_state != XCB_MAP_STATE_VIEWABLE)
                continue;
            if (x->id)
                return FALSE;
            x->id = w;
        } else if (depth && !find(x, w, title, depth - 1, budget))
            return FALSE;
    }
    return TRUE;
}
static gboolean checked(XTarget *x, xcb_void_cookie_t cookie) {
    g_autofree xcb_generic_error_t *error = xcb_request_check(x->c, cookie);
    return !error && !xcb_connection_has_error(x->c);
}
void x_close(XTarget *x) {
    if (x) {
        xcb_disconnect(x->c);
        g_free(x);
    }
}
XTarget *x_bind(int32_t pid, const char *title) {
    if (!g_getenv("DISPLAY") || g_getenv("WAYLAND_DISPLAY") || g_getenv("WAYLAND_SOCKET") ||
        !g_strcmp0(g_getenv("XDG_SESSION_TYPE"), "wayland"))
        return NULL;
    XTarget *x = g_new0(XTarget, 1);
    int screen;
    x->c = xcb_connect(NULL, &screen);
    x->process = pid;
    if (xcb_connection_has_error(x->c))
        goto fail;
    xcb_screen_iterator_t it = xcb_setup_roots_iterator(xcb_get_setup(x->c));
    while (it.rem && screen-- > 0)
        xcb_screen_next(&it);
    if (!it.rem)
        goto fail;
    x->root = it.data->root;
    x->pid = atom(x, "_NET_WM_PID");
    x->title = atom(x, "_NET_WM_NAME");
    x->utf8 = atom(x, "UTF8_STRING");
    int budget = 4096;
    if (!x->pid || !x->title || !x->utf8 || !find(x, x->root, title, 1, &budget) || !x->id)
        goto fail;
    uint32_t mask = XCB_EVENT_MASK_STRUCTURE_NOTIFY;
    if (!checked(x, xcb_change_window_attributes_checked(x->c, x->id, XCB_CW_EVENT_MASK, &mask)) ||
        !matches(x, x->id, title))
        goto fail;
    xcb_composite_query_version_reply_t *version =
        xcb_composite_query_version_reply(x->c, xcb_composite_query_version(x->c, 0, 4), NULL);
    if (version && (version->major_version || version->minor_version >= 2))
        x->capture = checked(x, xcb_composite_redirect_window_checked(
                                    x->c, x->id, XCB_COMPOSITE_REDIRECT_AUTOMATIC));
    free(version);
    return x;
fail:
    x_close(x);
    return NULL;
}
static gboolean destroyed(XTarget *x) {
    xcb_generic_event_t *event;
    while ((event = xcb_poll_for_event(x->c))) {
        if ((event->response_type & 127) == XCB_DESTROY_NOTIFY)
            x->dead = TRUE;
        free(event);
    }
    return x->dead || xcb_connection_has_error(x->c);
}
// GTK may delegate focus to a mapped input-only child. Never redirect
// events to the child or accept a foreign client embedded in the window.
static gboolean proxy(XTarget *x, xcb_window_t w) {
    if (w == XCB_NONE || w == XCB_INPUT_FOCUS_POINTER_ROOT)
        return FALSE;
    g_autofree xcb_query_tree_reply_t *tree =
        xcb_query_tree_reply(x->c, xcb_query_tree(x->c, w), NULL);
    if (!tree || tree->parent != x->id)
        return FALSE;
    g_autofree xcb_get_window_attributes_reply_t *a =
        xcb_get_window_attributes_reply(x->c, xcb_get_window_attributes(x->c, w), NULL);
    uint32_t parent, child;
    return a && a->_class == XCB_WINDOW_CLASS_INPUT_ONLY &&
           a->map_state == XCB_MAP_STATE_VIEWABLE && owned(x, x->id, &parent) &&
           owned(x, w, &child) && parent && parent == child;
}
int x_validate(md_session *s, gboolean foreground) {
    XTarget *x = s->x;
    if (!x)
        return MD_UNSUPPORTED;
    if (destroyed(x) || !matches(x, x->id, s->title))
        return MD_STALE;
    g_autofree xcb_get_window_attributes_reply_t *a =
        xcb_get_window_attributes_reply(x->c, xcb_get_window_attributes(x->c, x->id), NULL);
    if (!a || a->override_redirect || a->map_state != XCB_MAP_STATE_VIEWABLE)
        return MD_REFUSED;
    xcb_screen_iterator_t screens = xcb_setup_roots_iterator(xcb_get_setup(x->c));
    gboolean bgra = FALSE;
    for (; screens.rem; xcb_screen_next(&screens)) {
        if (screens.data->root != x->root)
            continue;
        xcb_depth_iterator_t depths = xcb_screen_allowed_depths_iterator(screens.data);
        for (; depths.rem; xcb_depth_next(&depths)) {
            xcb_visualtype_iterator_t v = xcb_depth_visuals_iterator(depths.data);
            for (; v.rem; xcb_visualtype_next(&v)) {
                if (v.data->visual_id == a->visual &&
                    v.data->_class == XCB_VISUAL_CLASS_TRUE_COLOR && v.data->red_mask == 0xff0000 &&
                    v.data->green_mask == 0xff00 && v.data->blue_mask == 0xff)
                    bgra = TRUE;
            }
        }
    }
    if (!bgra)
        return MD_UNSUPPORTED;
    if (foreground) {
        g_autofree xcb_get_input_focus_reply_t *f =
            xcb_get_input_focus_reply(x->c, xcb_get_input_focus(x->c), NULL);
        if (!f || (f->focus != x->id && !proxy(x, f->focus)))
            return MD_REFUSED;
    }
    return destroyed(x) ? MD_STALE : MD_OK;
}

static int capture(md_session *s, uint8_t *out, uint32_t capacity, uint32_t *width,
                   uint32_t *height, gboolean remember) {
    if (!width || !height)
        return MD_REFUSED;
    *width = *height = 0;
    int r = begin_read(s, 0, FALSE);
    if (r != MD_OK)
        return r;
    XTarget *x = s->x;
    if (!x || !x->capture)
        return MD_UNSUPPORTED;
    r = x_validate(s, FALSE);
    if (r != MD_OK)
        return r;
    xcb_pixmap_t pix = xcb_generate_id(x->c);
    if (!checked(x, xcb_composite_name_window_pixmap_checked(x->c, x->id, pix)))
        return MD_UNKNOWN;
    g_autofree xcb_get_geometry_reply_t *g =
        xcb_get_geometry_reply(x->c, xcb_get_geometry(x->c, pix), NULL);
    g_autofree xcb_get_image_reply_t *image = NULL;
    r = MD_UNSUPPORTED;
    if (!g || (g->depth != 24 && g->depth != 32) || (uint64_t)g->width * g->height > 33554432 ||
        xcb_get_setup(x->c)->image_byte_order != XCB_IMAGE_ORDER_LSB_FIRST)
        goto done;
    *width = g->width;
    *height = g->height;
    uint32_t bytes = *width * *height * 4;
    if (!out || bytes > capacity) {
        r = MD_UNMET;
        goto done;
    }
    image = xcb_get_image_reply(
        x->c,
        xcb_get_image(x->c, XCB_IMAGE_FORMAT_Z_PIXMAP, pix, 0, 0, g->width, g->height, UINT32_MAX),
        NULL);
    if (!image || (uint32_t)xcb_get_image_data_length(image) != bytes) {
        r = MD_UNKNOWN;
        goto done;
    }
    r = guard(s, 0);
    if (r != MD_OK)
        goto done;
    if (destroyed(x)) {
        r = MD_STALE;
        goto done;
    }
    memcpy(out, xcb_get_image_data(image), bytes);
    if (g->depth == 24)
        for (uint32_t i = 3; i < bytes; i += 4)
            out[i] = 255;
    if (remember) {
        x->width = g->width;
        x->height = g->height;
    }
done:
    xcb_free_pixmap(x->c, pix);
    xcb_flush(x->c);
    return r;
}

int32_t md_frame(md_session *s, uint8_t *out, uint32_t capacity, uint32_t *width,
                 uint32_t *height) {
    return capture(s, out, capacity, width, height, TRUE);
}

// A visual probe must never authorize pointer input or replace a frame
// after a resize. Only compare within the caller's last explicit capture.
int x_pixels(md_session *s, int x, int y, int w, int h, const char *expected) {
    int r = x_validate(s, TRUE);
    if (r != MD_OK)
        return r;
    uint32_t width = s->x->width, height = s->x->height;
    if (!width || !height)
        return MD_REFUSED;
    guint32 bytes = width * height * 4;
    g_autofree guint8 *frame = g_try_malloc(bytes);
    if (!frame)
        return MD_UNKNOWN;
    r = capture(s, frame, bytes, &width, &height, FALSE);
    if (r == MD_OK && (width != s->x->width || height != s->x->height))
        return MD_STALE;
    if (r != MD_OK)
        return r == MD_UNMET ? MD_STALE : r;
    if ((guint)x + w > width || (guint)y + h > height)
        return MD_REFUSED;
    g_autoptr(GChecksum) sum = g_checksum_new(G_CHECKSUM_SHA256);
    for (int i = y; i < y + h; ++i)
        g_checksum_update(sum, frame + (i * width + x) * 4, w * 4);
    return !strcmp(expected, g_checksum_get_string(sum));
}

// Core X events have the same 32-byte wire layout for keys, buttons and motion.
// No propagation or event mask: only the client that created this window receives them.
static gboolean emit(XTarget *x, uint8_t type, uint8_t detail, uint16_t state, int a, int b) {
    xcb_key_press_event_t event = {.response_type = type,
                                   .detail = detail,
                                   .state = state,
                                   .root = x->root,
                                   .event = x->id,
                                   .event_x = a,
                                   .event_y = b,
                                   .same_screen = TRUE};
    return checked(x, xcb_send_event_checked(x->c, FALSE, x->id, 0, (const char *)&event));
}
static int key(md_session *s, uint64_t gen, const char *chord) {
    XTarget *x = s->x;
    g_auto(GStrv) parts = g_strsplit(chord, "+", 6);
    int n = g_strv_length(parts);
    if (!n || n > 5)
        return MD_UNSUPPORTED;
    uint16_t state = 0;
    for (int i = 0; i < n - 1; i++) {
        int mod = !strcmp(parts[i], "Control") ? XCB_MOD_MASK_CONTROL
                  : !strcmp(parts[i], "Shift") ? XCB_MOD_MASK_SHIFT
                  : !strcmp(parts[i], "Alt")   ? XCB_MOD_MASK_1
                  : !strcmp(parts[i], "Meta")  ? XCB_MOD_MASK_4
                                               : 0;
        if (!mod || (mod & state))
            return MD_UNSUPPORTED;
        state |= mod;
    }
    const char *name = parts[n - 1];
    xcb_keysym_t symbol = 0;
    if (strlen(name) == 1 && g_ascii_isalnum(*name))
        symbol = g_ascii_tolower(*name);
    static const struct {
        const char *name;
        xcb_keysym_t key;
    } keys[] = {{"Enter", XK_Return},        {"Tab", XK_Tab},
                {"Escape", XK_Escape},       {"Space", XK_space},
                {"Backspace", XK_BackSpace}, {"Delete", XK_Delete},
                {"Home", XK_Home},           {"End", XK_End},
                {"ArrowUp", XK_Up},          {"ArrowDown", XK_Down},
                {"ArrowLeft", XK_Left},      {"ArrowRight", XK_Right}};
    for (size_t i = 0; i < G_N_ELEMENTS(keys); i++)
        if (!strcmp(name, keys[i].name))
            symbol = keys[i].key;
    if (!symbol)
        return MD_UNSUPPORTED;
    xcb_key_symbols_t *table = xcb_key_symbols_alloc(x->c);
    if (!table)
        return MD_UNKNOWN;
    g_autofree xcb_keycode_t *codes = xcb_key_symbols_get_keycode(table, symbol);
    uint8_t code = codes && xcb_key_symbols_get_keysym(table, codes[0], 0) == symbol ? codes[0] : 0;
    xcb_key_symbols_free(table);
    if (!code)
        return MD_UNSUPPORTED;
    int r = guard(s, gen);
    if (r != MD_OK)
        return r;
    return emit(x, XCB_KEY_PRESS, code, state, 0, 0) && emit(x, XCB_KEY_RELEASE, code, state, 0, 0)
               ? MD_OK
               : MD_UNKNOWN;
}
static gboolean inside(XTarget *x, int a, int b) {
    return a >= 0 && b >= 0 && a < x->width && b < x->height && a <= INT16_MAX && b <= INT16_MAX;
}
int x_send(md_session *s, uint64_t gen, int op, const char *value, int a, int b, int c, int d) {
    int r = x_validate(s, TRUE);
    if (r != MD_OK)
        return r;
    XTarget *x = s->x;
    if (op == MD_KEY)
        r = key(s, gen, value);
    else {
        if (!inside(x, a, b) || (op == MD_DRAG && !inside(x, c, d)))
            return MD_REFUSED;
        g_autofree xcb_get_geometry_reply_t *g =
            xcb_get_geometry_reply(x->c, xcb_get_geometry(x->c, x->id), NULL);
        if (!g || g->width != x->width || g->height != x->height)
            return MD_STALE;
        r = guard(s, gen);
        if (r != MD_OK)
            return r;
        if (op == MD_SCROLL) {
            if ((!c && !d) || c > 64 || c < -64 || d > 64 || d < -64)
                return MD_REFUSED;
            for (int i = 0; i < abs(c) + abs(d); i++) {
                if (i && (g_cancellable_is_cancelled(s->cancel) || x_validate(s, TRUE) != MD_OK)) {
                    r = MD_UNKNOWN;
                    break;
                }
                int button = i < abs(c) ? (c > 0 ? 7 : 6) : (d > 0 ? 5 : 4);
                if (!emit(x, XCB_BUTTON_PRESS, button, 0, a, b) ||
                    !emit(x, XCB_BUTTON_RELEASE, button, 0, a, b)) {
                    r = MD_UNKNOWN;
                    break;
                }
            }
        } else if (op == MD_MOVE)
            r = emit(x, XCB_MOTION_NOTIFY, 0, 0, a, b) ? MD_OK : MD_UNKNOWN;
        else {
            if (!emit(x, XCB_BUTTON_PRESS, 1, 0, a, b)) {
                ++s->generation;
                return MD_UNKNOWN;
            } else if (op == MD_DRAG) {
                if (!emit(x, XCB_MOTION_NOTIFY, 0, XCB_BUTTON_MASK_1, c, d))
                    r = MD_UNKNOWN;
                a = c;
                b = d;
            }
            if (!emit(x, XCB_BUTTON_RELEASE, 1, XCB_BUTTON_MASK_1, a, b))
                r = MD_UNKNOWN;
        }
    }
    if (r == MD_OK || r == MD_UNKNOWN)
        ++s->generation;
    return r;
}
