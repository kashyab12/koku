#include "md_driver.h"

extern "C" uint64_t cpp_batch(md_session *s, uint64_t after, int32_t expected,
                              uint64_t generation, uint64_t count) {
    for (uint64_t i = 0; i < count; ++i) {
        uint64_t gen = 0;
        if (md_wait(s, after, 0, &gen) != expected || gen != generation) return i;
    }
    return count;
}
