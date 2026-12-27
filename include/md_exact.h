#ifndef MAKO_DRIVER_EXACT_H
#define MAKO_DRIVER_EXACT_H
#include "md_driver.h"
#ifdef __cplusplus
extern "C" {
#endif

/* Optional adapter capability. Prove all fields at bind and keep the session
   pinned to that instance through every read and dispatch. A lost identity
   permanently invalidates this handle. Never substitute another window.
   Semantic operations require an independent native-to-accessible mapping.
   Revalidate identity, generation and cancellation after target resolution,
   immediately before every dispatch. Worker preflight alone cannot do this.
   Return MD_UNSUPPORTED when this proof is unavailable. On failure leave
   *out NULL. The v1 session and cancellation rules continue to apply. */
int32_t md_open_exact_v1(int32_t pid, const char *title, uint32_t flags,
                         uint64_t window, uint64_t birth, uint64_t lifetime,
                         md_session **out);
/* Required with md_open_exact_v1. Called at observation and input fences.
   A failed check retires the binding, even if the fields later match again. */
int32_t md_validate_exact_v1(md_session *s, uint64_t window, uint64_t birth, uint64_t lifetime);

#ifdef __cplusplus
}
#endif
#endif
