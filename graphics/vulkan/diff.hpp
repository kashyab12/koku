#pragma once
#include "../diff.hpp"

namespace md::graphics {

// Fixed-size, single-owner pair of device-local packed BGRA8 images.
// Keep originals for fallback. A lost device can invalidate its mappings.
class VulkanPair {
public:
    virtual ~VulkanPair() = default;
    virtual std::size_t buffer_bytes() const noexcept = 0;
    virtual bool upload(std::span<const std::uint8_t> before,
                        std::span<const std::uint8_t> after) noexcept = 0;
    // Returns false without changing the map if no valid pair is available,
    // the map is too small, or dispatch failed. A failed dispatch retires the pair.
    virtual bool resident(Map out) noexcept = 0;
    // Recommended path for CPU-owned images. Retries only the pure comparison.
    Result compare(std::span<const std::uint8_t> before,
                   std::span<const std::uint8_t> after, Map out) noexcept;

protected:
    explicit VulkanPair(Size size) : extent(size) {}
    const Size extent;
};

// Null means use the free compare function with the original frames.
std::unique_ptr<VulkanPair> make_vulkan(Size) noexcept;

} // namespace md::graphics
