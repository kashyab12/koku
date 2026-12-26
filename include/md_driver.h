#ifndef MAKO_DRIVER_H
#define MAKO_DRIVER_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* v1 experimental local ABI. One serialized owner per handle. No implicit activation,
   global input fallback or automatic retry. Only the caller closes a live handle.
   Strings are borrowed, NUL-terminated UTF-8. All rectangles are window-local. */
typedef struct md_session md_session;
enum md_result {
    MD_OK = 1, MD_UNMET = 0, MD_REFUSED = -1, MD_UNKNOWN = -2,
    MD_STALE = -3, MD_UNSUPPORTED = -4, MD_CANCELLED = -5, MD_TIMEOUT = -6
};
enum md_op {
    MD_PRESS = 1, MD_SET = 2, MD_CLICK = 3, MD_DRAG = 4, MD_SCROLL = 5,
    MD_KEY = 6, MD_TEXT = 7, MD_MOVE = 8
};
enum md_flag { MD_ALLOW_FOREGROUND = 1 };
/* Exact title plus PID at bind. Refuse duplicates. Never silently retarget. */
int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out);
void md_close(md_session *s);
/* Thread-safe sticky cancellation until close. Caller joins the worker before close. */
void md_cancel(md_session *s);
/* Observation generations are positive and monotone. Backend notifications may
   coalesce. Timeout zero performs an immediate read. On expiry return MD_TIMEOUT.
   After=0 requests current generation. A generation change is not proof of success. */
int32_t md_wait(md_session *s, uint64_t after, uint32_t timeout_ms, uint64_t *generation);
/* Probe an exact role and accessible name. NULL expected checks presence.
   Roles include button, textbox, label. Safe absence or mismatch is MD_UNMET. */
int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected);
/* Read a fresh, bounded UTF-8 accessibility tree as a JSON array of objects
   with role, name and optional value. Omit secret values. No partial documents.
   On insufficient capacity return MD_UNMET with required byte count in used.
   No trailing NUL is counted or required. */
int32_t md_tree(md_session *s, char *out, uint32_t capacity, uint32_t *used);
/* Capture only the bound window. Tight BGRA8, top left. The output dimensions
   are also the coordinate space for pointer actions. MD_UNMET for a size query
   or insufficient capacity. Reject overflow. No full-screen fallback. */
int32_t md_frame(md_session *s, uint8_t *out, uint32_t capacity, uint32_t *width, uint32_t *height);
/* Caller passes the generation observed for the action. Reject stale input.
   PRESS/SET use role and name. SET/TEXT use value. KEY uses a chord like
   Control+A, Meta+S or Enter. Pointer ops use x,y. DRAG ends at x2,y2.
   SCROLL uses x2,y2 as signed horizontal/vertical steps, positive right/down.
   MD_OK means dispatched, never verified. Return MD_UNKNOWN on uncertain
   or partially delivered input. Unsupported operations fail before input. */
int32_t md_send(md_session *s, uint64_t generation, int32_t op,
                const char *role, const char *name, const char *value,
                int32_t x, int32_t y, int32_t x2, int32_t y2);
#ifdef __cplusplus
}
#endif
#endif
