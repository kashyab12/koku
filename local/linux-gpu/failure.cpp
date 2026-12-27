// Link instead of the real Vulkan implementation to test losing the
// workspace after one correct dispatch and a partially written map.
#include "../../graphics/vulkan/diff.hpp"

#include <algorithm>

namespace md::graphics {
namespace {
class Fault final : public VulkanStream {
    std::span<const uint8_t> a, b;
public:
    explicit Fault(Size size) : VulkanStream(size) {}
    std::size_t buffer_bytes() const noexcept override { return 1; }
    bool upload(std::span<const uint8_t> first, std::span<const uint8_t> second) noexcept override {
        a = first;
        b = second;
        return true;
    }
    bool resident(Map out) noexcept override {
        return graphics::compare(extent, {a, extent.width*4}, {b, extent.width*4}, out) == Result::cpu;
    }
    bool advance(std::span<const uint8_t>, Map out) noexcept override {
        std::fill(out.begin(), out.end(), 99);
        return false;
    }
};
} // namespace

std::unique_ptr<VulkanStream> make_vulkan_stream(Size size, VulkanTarget) noexcept {
    return std::make_unique<Fault>(size);
}
} // namespace md::graphics
