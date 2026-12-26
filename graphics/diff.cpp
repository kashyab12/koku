#include "diff.hpp"

#include <algorithm>
#include <cstring>

namespace md::graphics {

static unsigned blocks(unsigned n) noexcept {
    return (n + tile - 1) / tile;
}

std::size_t Size::tiles() const noexcept {
    // Cap each packed image at 32 MiB and keep shader offsets in range.
    if (!width || !height || width > 8192 || height > 8192 ||
        width * height > 8 * 1024 * 1024)
        return 0;
    return blocks(width) * blocks(height);
}

static bool fits(Frame frame, Size size) noexcept {
    const auto row = size.width * 4;
    return frame.stride >= row && frame.bgra.size() >= row &&
           (frame.bgra.size() - row) / frame.stride >= size.height - 1;
}

Result compare(Size size, Frame a, Frame b, Map out) noexcept {
    const auto count = size.tiles();
    if (!count || out.size() < count || !fits(a, size) || !fits(b, size))
        return Result::invalid;

    auto* next = out.data();
    for (unsigned y = 0; y < size.height; y += tile) {
        const auto end = std::min(y + tile, size.height);
        for (unsigned x = 0; x < size.width; x += tile) {
            const auto bytes = 4 * std::min(tile, size.width - x);
            unsigned row = y;
            for (; row < end; ++row) {
                if (std::memcmp(a.bgra.data() + row * a.stride + x * 4,
                                b.bgra.data() + row * b.stride + x * 4, bytes))
                    break;
            }
            *next++ = row != end;
        }
    }
    return Result::cpu;
}

Result Workspace::compare(Map out) noexcept {
    const auto count = size_.tiles();
    if (!count || out.size() < count) return Result::invalid;
    const auto stride = size_.width * 4;
    Frame a{before(), stride}, b{after(), stride};
    if (!fits(a, size_) || !fits(b, size_)) return Result::invalid;
    if (!retired_ && dispatch(out.first(count))) return Result::accelerated;
    retired_ = true;
    // Overwrite even a partially produced map from the original, stable inputs.
    graphics::compare(size_, a, b, out);
    return Result::fallback;
}

} // namespace md::graphics
