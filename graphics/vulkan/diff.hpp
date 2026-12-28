#pragma once
#include "../diff.hpp"

namespace md::graphics {

// Fixed-size, single-owner pair of device-local packed BGRA8 images.
// A resize (including a new shape with the same byte count) needs a new pair.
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

// Selection is strict so a software run cannot satisfy a hardware check.
enum class VulkanTarget { hardware, nvidia, intel, software, amd };

class VulkanStream : public VulkanPair {
public:
    // After upload(a,b), advance(c) compares b and c. The map is symmetric.
    // Keep the last two originals for CPU fallback. Discard on failure.
    virtual bool advance(std::span<const std::uint8_t> next, Map out) noexcept = 0;

protected:
    using VulkanPair::VulkanPair;
};

std::unique_ptr<VulkanStream> make_vulkan_stream(Size, VulkanTarget) noexcept;

} // namespace md::graphics
