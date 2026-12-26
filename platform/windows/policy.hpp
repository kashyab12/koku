#pragma once
#include <cstdint>
#include <string>
#include <string_view>

namespace policy {
constexpr uint32_t pixelLimit = 64u * 1024 * 1024;
inline bool dimensions(int64_t w, int64_t h) {
    return w > 0 && h > 0 && w <= INT32_MAX && h <= INT32_MAX && w * h <= pixelLimit;
}
inline int absolute(int64_t offset, int span) {
    if (span <= 0 || span > 65536 || offset < 0 || offset >= span)
        return -1;
    // Invert floor(unit * span / 65536) with integer ceiling division.
    return int((offset * 65536 + span - 1) / span);
}
inline bool scroll(int steps) { return steps >= -273 && steps <= 273; }
inline std::string quote(std::string_view s) {
    std::string result = "\"";
    constexpr char hex[] = "0123456789abcdef";
    for (unsigned char c : s) {
        if (c < 32) {
            result += "\\u00";
            result += hex[c / 16];
            result += hex[c % 16];
        } else {
            if (c == '"' || c == '\\')
                result += '\\';
            result += char(c);
        }
    }
    return result + '"';
}
} // namespace policy
