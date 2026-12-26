#include "policy.hpp"
#include <cstdio>

int main() {
    using namespace policy;
    if (dimensions(-1, 1) || dimensions(1, 0) || dimensions(INT64_MAX, INT64_MAX) ||
        !dimensions(8192, 8192) || dimensions(8192, 8193))
        return 1;
    if (!scroll(-273) || !scroll(273) || scroll(INT32_MIN) || scroll(274))
        return 2;
    if (quote(std::string_view("\x00\n\"\\\xc3\xa9", 6)) != "\"\\u0000\\u000a\\\"\\\\\xc3\xa9\"")
        return 3;
    if (absolute(0, 0) != -1 || absolute(-1, 2) != -1 || absolute(2, 2) != -1 ||
        absolute(0, 65537) != -1)
        return 4;
    int n = 0;
    for (int span : {1, 2, 1280, 1920, 3840, 5760, 8192, 32767, 32769, 50001, 65535, 65536}) {
        for (int x = 0; x < span; ++x) {
            int v = absolute(x, span);
            if (v < 0 || v > 65535 || int64_t(v) * span / 65536 != x) {
                std::printf("span %d x %d mapped to %d\n", span, x, v);
                return 5;
            }
            ++n;
        }
    }
    std::printf("PASS bounds, wheel, JSON and %d coordinate round trips\n", n);
}
