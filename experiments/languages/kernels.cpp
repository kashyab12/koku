#include "md_driver.h"
#include <cstddef>

extern "C" void tiles(const uint32_t *a, size_t, const uint32_t *b, size_t,
                      uint64_t width, uint32_t *mask, size_t count) {
    uint64_t base = 0;
    for (size_t i = 0; i < count; ++i) {
        uint32_t delta = 0;
        for (uint64_t y = 0; y < 32; ++y) {
            auto row = base + y * width;
            auto left = a + row, right = b + row;
            for (uint64_t x = 0; x < 32; ++x)
                delta |= left[x] ^ right[x];
        }
        mask[i] = delta != 0;
        base += 32;
        if (base % width == 0) base += 31 * width;
    }
}

extern "C" uint64_t lookup(const uint32_t *nodes, size_t n, uint32_t role, uint32_t name) {
    for (size_t i = 0; i < n; i += 2)
        if (nodes[i] == role && nodes[i + 1] == name) return i / 2;
    return n / 2;
}

extern "C" int32_t dispatch_one(md_session *s) {
    uint64_t gen = 0, next = 0;
    auto r = md_wait(s, 0, 0, &gen);
    if (r != MD_OK) return r;
    r = md_probe(s, "textbox", "Filter", "old");
    if (r != MD_OK) return r;
    r = md_send(s, gen, MD_SET, "textbox", "Filter", "new", 0, 0, 0, 0);
    if (r != MD_OK) return r;
    if (md_wait(s, gen, 0, &next) != MD_OK || next <= gen) return MD_UNKNOWN;
    if (md_probe(s, "textbox", "Filter", "new") != MD_OK) return MD_UNKNOWN;
    return MD_OK;
}
