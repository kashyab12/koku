#include <glib.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W "Mako fixture"
#define CHECK(expr, expected)                                                                      \
    do {                                                                                           \
        int actual = (expr);                                                                       \
        if (actual != (expected)) {                                                                \
            fprintf(stderr, "%s: %s returned %d, wanted %d\n", mode, #expr, actual, expected);     \
            return 1;                                                                              \
        }                                                                                          \
        ++checks;                                                                                  \
    } while (0)

#include "md_driver.h"
#include <json-glib/json-glib.h>
#include <signal.h>
#include <gdk-pixbuf/gdk-pixbuf.h>
static uint64_t current(md_session *s) {
    uint64_t gen = 0;
    if (md_wait(s, 0, 0, &gen) != MD_OK)
        return 0;
    return gen;
}
// GTK may emit more events after a successful probe. Wait before planning the next
// independent action. A stale dispatch still fails the test and is never retried.
static int settled(md_session *s, uint32_t ms) {
    uint64_t gen = current(s);
    gint64 deadline = g_get_monotonic_time() + 2000000;
    while (g_get_monotonic_time() < deadline) {
        int r = md_wait(s, gen, ms, &gen);
        if (r == MD_TIMEOUT)
            return MD_OK;
        if (r != MD_OK)
            return r;
    }
    return MD_TIMEOUT;
}
static int send(md_session *s, int op, const char *role, const char *name, const char *value, int x,
                int y, int a, int b) {
    return md_send(s, current(s), op, role, name, value, x, y, a, b);
}
static int await_value(md_session *s, const char *role, const char *name, const char *expected) {
    gint64 deadline = g_get_monotonic_time() + 2000000;
    while (g_get_monotonic_time() < deadline) {
        uint64_t gen = current(s);
        int r = md_probe(s, role, name, expected);
        if (r != MD_UNMET)
            return r;
        md_wait(s, gen, 50, &gen);
    }
    return MD_TIMEOUT;
}
static gpointer cancel(gpointer data) {
    g_usleep(20000);
    md_cancel(data);
    return NULL;
}
static int ready(int pid, const char *title, int flags, md_session **out) {
    gint64 deadline = g_get_monotonic_time() + 3000000;
    int r;
    do {
        r = md_open(pid, title, flags, out);
        if (r != MD_UNMET)
            return r;
        g_usleep(20000);
    } while (g_get_monotonic_time() < deadline);
    return r;
}
#define PRESS send(s, MD_PRESS, "button", "Add", NULL, 0, 0, 0, 0)
#define SET(v) send(s, MD_SET, "textbox", "Input", v, 0, 0, 0, 0)
#define POINTER(op) send(s, op, NULL, NULL, NULL, 10, 10, 20, 20)
static int compare(const void *a, const void *b) {
    gint64 x = *(const gint64 *)a, y = *(const gint64 *)b;
    return (x > y) - (x < y);
}
#define N 30
static void report(const char *metric, gint64 *values) {
    qsort(values, N, sizeof *values, compare);
    printf("%s %s n=%d p50=%lldus p95=%lldus\n", g_getenv("GDK_BACKEND"), metric, N,
           (long long)values[14], (long long)values[28]);
}
static gboolean screenshot(uint8_t *frame, uint32_t w, uint32_t h) {
    guint32 contrast = 0;
    for (uint32_t i = 0; i < w * h * 4; i += 4) {
        contrast += frame[i] != frame[0];
        uint8_t blue = frame[i];
        frame[i] = frame[i + 2];
        frame[i + 2] = blue;
    }
    if (contrast < w * h / 20)
        return FALSE;
    g_autoptr(GdkPixbuf) image =
        gdk_pixbuf_new_from_data(frame, GDK_COLORSPACE_RGB, TRUE, 8, w, h, w * 4, NULL, NULL);
    return gdk_pixbuf_save(image, "window.png", "png", NULL, NULL);
}
int main(int argc, char **argv) {
    if (argc != 3)
        return 2;
    int pid = atoi(argv[1]), checks = 0;
    const char *mode = argv[2];
    gboolean active = !strcmp(mode, "active"),
             wayland = !strcmp(g_getenv("GDK_BACKEND"), "wayland");
    md_session *s = NULL, *other = NULL;
    int r;
    if (!strcmp(mode, "explicit-dialog")) {
        CHECK(ready(pid, "Foreground", MD_ALLOW_FOREGROUND, &s), MD_OK);
        CHECK(md_open(pid, W, MD_ALLOW_FOREGROUND, &other), MD_REFUSED);
        CHECK(md_open(pid, "Foreground", 0, &other), MD_REFUSED);
        CHECK(md_probe(s, "dialog-closed", "Foreground", NULL), MD_UNMET);
        CHECK(md_probe(s, "dialog-closed", W, NULL), MD_REFUSED);
        CHECK(md_probe(s, "textbox", "Decoy", ""), MD_OK);
        CHECK(send(s, MD_KEY, NULL, NULL, "Enter", 0, 0, 0, 0), MD_REFUSED);
        CHECK(send(s, MD_TEXT, NULL, NULL, "no", 0, 0, 0, 0), MD_REFUSED);
        CHECK(send(s, MD_SET, "textbox", "Decoy", "no", 0, 0, 0, 0), MD_REFUSED);
        CHECK(POINTER(MD_CLICK), MD_REFUSED);
        CHECK(md_probe(s, "textbox", "Decoy", ""), MD_OK);
        goto done;
    }
    r = ready(pid, W, active ? MD_ALLOW_FOREGROUND : 0, &s);
    if (!strcmp(mode, "modal") || !strcmp(mode, "twin")) {
        CHECK(r, MD_REFUSED);
        CHECK(s == NULL, 1);
        goto done;
    }
    CHECK(r, MD_OK);
    CHECK(await_value(s, "label", "Count", "0"), MD_OK);
    CHECK(settled(s, 100), MD_OK);
    if (!strcmp(mode, "no-composite")) {
        uint32_t w = 1, h = 1;
        CHECK(md_frame(s, NULL, 0, &w, &h), MD_UNSUPPORTED);
        CHECK(w == 0 && h == 0, 1);
    } else if (!strcmp(mode, "disabled") || !strcmp(mode, "duplicate")) {
        CHECK(PRESS, MD_REFUSED);
        CHECK(md_probe(s, "label", "Count", "0"), MD_OK);
        if (!strcmp(mode, "duplicate")) {
            CHECK(md_probe(s, "textbox", "Input", ""), MD_REFUSED);
            CHECK(SET("bad"), MD_REFUSED);
        }
    } else if (!strcmp(mode, "toggle")) {
        char tree[4096];
        uint32_t used;
        CHECK(md_tree(s, tree, sizeof tree, &used), MD_OK);
        CHECK(used < sizeof tree, 1);
        tree[used] = 0;
        CHECK(strstr(tree, "togglebutton") != NULL, 1);
        CHECK(md_probe(s, "button", "Switch", NULL), MD_UNMET);
        CHECK(md_probe(s, "togglebutton", "Switch", "unchecked"), MD_OK);
        CHECK(md_probe(s, "togglebutton", "Switch", "checked"), MD_UNMET);
        CHECK(md_probe(s, "toggle-cycle", "Switch", NULL), MD_UNMET);
        CHECK(send(s, MD_PRESS, "button", "Switch", NULL, 0, 0, 0, 0), MD_REFUSED);
        CHECK(send(s, MD_PRESS, "togglebutton", "Disabled", NULL, 0, 0, 0, 0), MD_REFUSED);
        CHECK(send(s, MD_PRESS, "togglebutton", "Duplicate", NULL, 0, 0, 0, 0), MD_REFUSED);
        CHECK(md_probe(s, "label", "Count", "0"), MD_OK);
        CHECK(send(s, MD_PRESS, "togglebutton", "Switch", NULL, 0, 0, 0, 0), MD_OK);
        CHECK(await_value(s, "label", "Count", "1"), MD_OK);
        CHECK(md_probe(s, "togglebutton", "Switch", "checked"), MD_OK);
        CHECK(md_probe(s, "toggle-cycle", "Switch", NULL), MD_UNMET);
        CHECK(md_probe(s, "window-title", W, NULL), MD_REFUSED);
    } else if (!strcmp(mode, "readonly")) {
        CHECK(SET("bad"), MD_REFUSED);
        CHECK(md_probe(s, "textbox", "Input", ""), MD_OK);
    } else if (!strcmp(mode, "resize") || !strcmp(mode, "replace-control") ||
               !strcmp(mode, "add-twin") || !strcmp(mode, "role-twin") ||
               g_str_has_prefix(mode, "late-")) {
        char tree[4096];
        uint32_t used;
        CHECK(md_tree(s, tree, sizeof tree, &used), MD_OK);
        uint64_t gen = current(s), next;
        CHECK(kill(pid, SIGUSR1), 0);
        CHECK(md_wait(s, gen, 1000, &next), MD_OK);
        CHECK(next > gen, 1);
        CHECK(md_send(s, gen, MD_PRESS, "button", "Add", NULL, 0, 0, 0, 0), MD_STALE);
        CHECK(settled(s, 50), MD_OK);
        if (g_str_has_prefix(mode, "late-")) {
            CHECK(md_tree(s, tree, sizeof tree, &used), MD_REFUSED);
            CHECK(used, 0);
            CHECK(PRESS, MD_REFUSED);
            goto done;
        }
        if (!strcmp(mode, "role-twin")) {
            CHECK(PRESS, MD_REFUSED);
            CHECK(md_probe(s, "button", "Add", NULL), MD_REFUSED);
            CHECK(md_probe(s, "label", "Count", "0"), MD_OK);
            goto done;
        }
        uint64_t prior = current(s);
        int changed = strcmp(mode, "resize") && !g_strcmp0(g_getenv("MD_LINUX_PIPELINE"), "1");
        CHECK(md_tree(s, tree, sizeof tree, &used), changed ? MD_STALE : MD_OK);
        if (changed) {
            CHECK(used, 0);
            CHECK(current(s) > prior, 1);
            CHECK(md_tree(s, tree, sizeof tree, &used), MD_OK);
        }
        if (!strcmp(mode, "add-twin"))
            CHECK(PRESS, MD_REFUSED);
        CHECK(md_probe(s, "label", "Count", "0"), MD_OK);
    } else if (active) {
        CHECK(settled(s, 25), MD_OK);
        CHECK(send(s, MD_TEXT, NULL, NULL, "abcλ🌿", 0, 0, 0, 0), MD_OK);
        CHECK(await_value(s, "textbox", "Input", "abcλ🌿"), MD_OK);
        CHECK(md_probe(s, "focused-textbox", "Input", "abcλ🌿"), MD_OK);
        CHECK(md_probe(s, "focused-textbox", "Input", "abcλ"), MD_UNMET);
        CHECK(md_probe(s, "focused-textbox", "Decoy", "abcλ🌿"), MD_REFUSED);
        CHECK(md_probe(s, "focused-textbox", "Input", NULL), MD_REFUSED);
        uint32_t w, h;
        CHECK(settled(s, 25), MD_OK);
        CHECK(md_frame(s, NULL, 0, &w, &h), wayland ? MD_UNSUPPORTED : MD_UNMET);
        if (wayland) {
            CHECK(settled(s, 25), MD_OK);
            CHECK(POINTER(MD_CLICK), MD_UNSUPPORTED);
            CHECK(send(s, MD_KEY, NULL, NULL, "Enter", 0, 0, 0, 0), MD_UNSUPPORTED);
        } else {
            CHECK(w > 20 && h > 20, 1);
            g_autofree uint8_t *frame = g_malloc(w * h * 4);
            CHECK(md_frame(s, frame, w * h * 4 - 1, &w, &h), MD_UNMET);
            gint64 samples[N];
            for (int i = 0; i < N; i++) {
                gint64 start = g_get_monotonic_time();
                CHECK(md_frame(s, frame, w * h * 4, &w, &h), MD_OK);
                samples[i] = g_get_monotonic_time() - start;
            }
            CHECK(screenshot(frame, w, h), TRUE);
            printf("XComposite %ux%u\n", w, h);
            report("frame", samples);
            CHECK(send(s, MD_CLICK, NULL, NULL, NULL, w, 1, 0, 0), MD_REFUSED);
            CHECK(send(s, MD_SCROLL, NULL, NULL, NULL, 1, 1, INT32_MIN, 1), MD_REFUSED);
            CHECK(send(s, MD_KEY, NULL, NULL, "Invalid+X", 0, 0, 0, 0), MD_UNSUPPORTED);
            CHECK(send(s, MD_KEY, NULL, NULL, "Control+A", 0, 0, 0, 0), MD_OK);
            CHECK(await_value(s, "label", "Observed", "control"), MD_OK);
            CHECK(settled(s, 25), MD_OK);
            CHECK(POINTER(MD_MOVE), MD_OK);
            CHECK(await_value(s, "label", "Observed", "move"), MD_OK);
            CHECK(settled(s, 25), MD_OK);
            CHECK(POINTER(MD_CLICK), MD_OK);
            CHECK(await_value(s, "label", "Observed", "click"), MD_OK);
            CHECK(settled(s, 25), MD_OK);
            CHECK(POINTER(MD_DRAG), MD_OK);
            CHECK(await_value(s, "label", "Observed", "drag"), MD_OK);
            CHECK(settled(s, 25), MD_OK);
            CHECK(send(s, MD_SCROLL, NULL, NULL, NULL, 10, 10, 0, 1), MD_OK);
            CHECK(await_value(s, "label", "Observed", "down"), MD_OK);
        }
    } else {
        CHECK(md_probe(s, "focused-textbox", "Input", ""), MD_REFUSED);
        CHECK(md_open(pid, "Mako", 0, &other), MD_UNMET);
        CHECK(md_open(2147483647, W, 0, &other), MD_UNMET);
        CHECK(md_open(pid, W, 2, &other), MD_REFUSED);
        CHECK(md_open(pid, W, MD_ALLOW_FOREGROUND, &other), MD_OK);
        CHECK(md_probe(other, "window-title", W, NULL), MD_OK);
        CHECK(md_probe(other, "window-title", "Foreground", NULL), MD_REFUSED);
        CHECK(md_probe(other, "window-title", "Unrelated", NULL), MD_UNMET);
        CHECK(md_probe(other, "dialog-closed", W, NULL), MD_REFUSED);
        CHECK(send(other, MD_KEY, NULL, NULL, "Enter", 0, 0, 0, 0), MD_REFUSED);
        md_close(other);
        CHECK(md_open(pid, "Foreground", 0, &other), MD_OK);
        CHECK(md_probe(s, "textbox", "Decoy", NULL), MD_UNMET);
        CHECK(md_probe(s, "textbox", "Private", NULL), MD_UNMET);
        CHECK(md_probe(s, "button", "add", NULL), MD_UNMET);
        CHECK(md_probe(s, "button", "Add", "Add"), MD_OK);
        CHECK(md_probe(s, "button", "Add", "Other"), MD_UNMET);
        CHECK(POINTER(MD_CLICK), MD_REFUSED);
        CHECK(SET("\xff"), MD_REFUSED);
        CHECK(SET(NULL), MD_REFUSED);
        uint64_t gen = current(s), next = 0;
        CHECK(gen > 0, 1);
        CHECK(md_wait(s, gen, 0, &next), MD_TIMEOUT);
        CHECK(md_wait(s, UINT64_MAX, 20, &next), MD_TIMEOUT);
        gen = current(s);
        CHECK(kill(pid, SIGUSR1), 0);
        CHECK(md_wait(s, gen, 1000, &next), MD_OK);
        CHECK(next > gen, 1);
        CHECK(await_value(s, "label", "Count", "pulse"), MD_OK);
        CHECK(md_send(s, gen, MD_PRESS, "button", "Add", NULL, 0, 0, 0, 0), MD_STALE);
        CHECK(SET("λ🌿\""), MD_OK);
        CHECK(await_value(s, "textbox", "Input", "λ🌿\""), MD_OK);
        CHECK(md_probe(other, "textbox", "Decoy", ""), MD_OK);
        uint32_t n = 0;
        CHECK(md_tree(s, NULL, 0, &n), MD_UNMET);
        CHECK(n > 0, 1);
        g_autofree char *json = g_malloc0(n + 1);
        CHECK(md_tree(s, json, n - 1, &n), MD_UNMET);
        CHECK(*json, 0);
        CHECK(md_tree(s, json, n, &n), MD_OK);
        g_autoptr(JsonNode) root = json_from_string(json, NULL);
        CHECK(root && JSON_NODE_HOLDS_ARRAY(root), 1);
        CHECK(strstr(json, "omit-this-fixture") == NULL, 1);
        CHECK(strstr(json, "λ🌿") != NULL, 1);
        gint64 set[N], probe[N], total[N];
        for (int i = 0; i < N; i++) {
            char value[32];
            snprintf(value, sizeof value, "sample-%d", i);
            CHECK(settled(s, 25), MD_OK);
            gint64 start = g_get_monotonic_time();
            CHECK(SET(value), MD_OK);
            gint64 dispatched = g_get_monotonic_time();
            CHECK(md_probe(s, "textbox", "Input", value), MD_OK);
            gint64 verified = g_get_monotonic_time();
            set[i] = dispatched - start;
            probe[i] = verified - dispatched;
            total[i] = verified - start;
        }
        report("set", set);
        report("probe", probe);
        report("verified edit", total);
        CHECK(settled(s, 25), MD_OK);
        CHECK(PRESS, MD_OK);
        CHECK(await_value(s, "label", "Count", "1"), MD_OK);
        CHECK(md_probe(other, "textbox", "Decoy", ""), MD_OK);
        GThread *thread = g_thread_new("cancel", cancel, other);
        CHECK(md_wait(other, UINT64_MAX, 2000, &next), MD_CANCELLED);
        g_thread_join(thread);
        CHECK(md_probe(other, "textbox", "Decoy", ""), MD_CANCELLED);
        md_close(other);
        CHECK(kill(pid, SIGUSR2), 0);
        gint64 deadline = g_get_monotonic_time() + 2000000;
        do {
            r = md_probe(s, "label", "Count", "1");
        } while (r != MD_STALE && g_get_monotonic_time() < deadline);
        CHECK(r, MD_STALE);
        CHECK(PRESS, MD_STALE);
        CHECK(kill(pid, SIGTERM), 0);
        CHECK(md_wait(s, UINT64_MAX, 2000, &next), MD_STALE);
    }
done:
    md_close(s);
    printf("%s %s passed %d checks\n", g_getenv("GDK_BACKEND"), mode, checks);
    return 0;
}
