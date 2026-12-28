#pragma once
#include "metal_surface.hpp"

namespace md::graphics::detail {
// Only the stream owns immutable samples across calls. A normal comparator
// must release both inputs when it returns.
[[gnu::visibility("hidden")]]
std::unique_ptr<SurfaceMetal> make_stream_metal(Size) noexcept;
}
