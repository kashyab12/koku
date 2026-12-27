#ifndef MAKO_WORKER_BRIDGE_H
#define MAKO_WORKER_BRIDGE_H

#include <stdint.h>

// Private to the worker. Only the owner calls these functions. String slots
// borrow bytes from the active request and expire at mw_reply.
enum { MW_MAX_STEPS = 32, MW_STEP_STRINGS = 9 };

#ifdef __cplusplus
extern "C" {
#endif

int32_t mw_start(void);
uint32_t mw_next(void);
uint32_t mw_word(void);
uint64_t mw_long(void);
int32_t mw_string(uint32_t slot);
int32_t mw_complete(void);
int32_t mw_elapsed(void);
void mw_reply(int32_t status, int32_t cause, uint64_t generation, uint32_t verified);
int32_t mw_open(uint32_t pid, uint32_t flags, uint64_t window, uint64_t birth, uint64_t lifetime);
int32_t mw_revoked(void);
int32_t mw_validate(void);
void mw_close(void);
int32_t mw_wait(uint64_t after, uint32_t timeout);
uint64_t mw_generation(void);
int32_t mw_probe(uint32_t slot);
int32_t mw_send(uint64_t gen, uint32_t op, uint32_t slot,
                uint32_t x, uint32_t y, uint32_t dx, uint32_t dy);
int32_t mw_read(uint32_t frame, uint32_t capacity);

#ifdef __cplusplus
}
#endif
#endif
