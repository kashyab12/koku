// Private Xvfb only. Reach the monitor for fault injection without an ABI hook.
#include "../../engine/linux_exact.c"
#include <assert.h>
#include <sys/socket.h>

int main(int argc, char **argv) {
    assert(argc == 5 && !g_strcmp0(g_getenv("PRIVATE_WINDOW_PROOF"), "1"));
    int pid = atoi(argv[1]);
    uint64_t id = g_ascii_strtoull(argv[2], NULL, 10);
    uint64_t birth = g_ascii_strtoull(argv[3], NULL, 10);
    uint64_t tag = g_ascii_strtoull(argv[4], NULL, 10);
    enum { REWRITE, UNSUBSCRIBE, DISCONNECT, CANCEL };
    for (int fault = REWRITE; fault <= CANCEL; ++fault) {
        md_session *s = NULL;
        assert(md_open_exact_v1(pid, "Mako fixture", 0, id, birth, tag, &s) == MD_OK);
        Grant *grant = g_object_get_data(G_OBJECT(s->cancel), "fixture-grant");
        XTarget *watch = grant->watch;
        char buffer[65536];
        uint32_t used;
        assert(md_tree(s, buffer, sizeof buffer, &used) == MD_OK && used);
        if (fault == REWRITE) {
            uint32_t words[] = {(uint32_t)tag, tag >> 32};
            assert(checked(s->x, xcb_change_property_checked(s->x->c, XCB_PROP_MODE_REPLACE,
                           id, grant->tag, XCB_ATOM_CARDINAL, 32, 2, words)));
        } else if (fault == UNSUBSCRIBE) {
            uint32_t mask = XCB_EVENT_MASK_STRUCTURE_NOTIFY;
            assert(checked(watch, xcb_change_window_attributes_checked(
                                      watch->c, id, XCB_CW_EVENT_MASK, &mask)));
        } else if (fault == DISCONNECT) {
            assert(shutdown(xcb_get_file_descriptor(watch->c), SHUT_RDWR) == 0);
        } else {
            md_cancel(s);
        }
        int expected = fault == CANCEL ? MD_CANCELLED : MD_STALE;
        assert(md_tree(s, buffer, sizeof buffer, &used) == expected && !used);
        if (fault == UNSUBSCRIBE) {
            uint32_t mask = WATCH_MASK;
            assert(checked(watch, xcb_change_window_attributes_checked(
                                      watch->c, id, XCB_CW_EVENT_MASK, &mask)));
        }
        if (fault != CANCEL)
            assert(md_validate_exact_v1(s, id, birth, tag) == MD_STALE);
        md_close(s);
    }
    g_print("PASS direct ABI refused identical rewrite, mask loss, disconnect and cancellation\n");
}
