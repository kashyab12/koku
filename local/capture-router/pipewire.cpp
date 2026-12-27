// Optional standalone example. Requires the sibling PipeWire experiment.
#include "../pipewire-capture/ingest.hpp"
#include "capture.hpp"
#include "vulkan/diff.hpp"
#include <array>
#include <cassert>

#ifdef NDEBUG
#error Assertions required
#endif

namespace g = md::graphics;
namespace route = g::routing;

// Call only after consume() verifies sequence, format, target and pixels.
// The two owned frames must belong to one still-authorized generation.
// No buffers or pointers escape the call. Ingestion has already read back
// any Vulkan output, so both inputs are host-resident.
class Pairs {
    g::Size size;
    route::Router router;
    std::unique_ptr<g::VulkanStream> gpu;

public:
    Pairs(g::Size extent, g::VulkanTarget target)
        : size(extent), router(size), gpu(g::make_vulkan_stream(size, target)) {}

    g::Result compare(const experiment::Frame& a, const experiment::Frame& b, g::Map map) {
        auto matches = [&](const experiment::Frame& f) {
            return f.width == size.width && f.height == size.height;
        };
        if (!size.tiles() || !matches(a) || !matches(b) || !a.sequence || b.sequence <= a.sequence)
            return g::Result::invalid;
        auto packed = [](const experiment::Frame& f) {
            return f.stride == 4 * f.width && f.bgra.size() == size_t(f.height) * f.stride;
        };
        size_t transfers = size.width * size.height * 8 + size.tiles() * 4;
        return router.compare({route::Storage::host, 0, transfers}, map, gpu && packed(a) && packed(b),
            [&] { return g::compare(size, {a.bgra, a.stride}, {b.bgra, b.stride}, map); },
            [&] { return gpu->compare(a.bgra, b.bgra, map); });
    }
};

int main() {
    Pairs pairs({33, 2}, g::VulkanTarget::software);
    experiment::Frame a{33, 2, 132, 1, experiment::Bytes(264)};
    auto b = a;
    std::array<uint32_t, 3> map{7, 7, 7};
    assert(pairs.compare(a, b, map) == g::Result::invalid && map.front() == 7);
    b.sequence = 2;
    assert(pairs.compare(a, b, map) == g::Result::cpu && !map[0] && !map[1]);
    a.sequence = 3;
    a.bgra.back() = 255;
    assert(pairs.compare(b, a, map) == g::Result::accelerated);
    assert(!map[0] && map[1] && map.back() == 7);
    b.width = 32;
    assert(pairs.compare(b, a, map) == g::Result::invalid);
    b.width = 33;
    b.bgra.pop_back();
    assert(pairs.compare(b, a, map) == g::Result::invalid);
}
