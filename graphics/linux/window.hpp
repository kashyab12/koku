#pragma once

#include "../vulkan/diff.hpp"
#include <optional>
#include <xcb/xcb.h>

namespace md::graphics::x11 {

// The caller owns the authorization and durable identity check. Revalidate
// this exact window on this server. Do not consume events or retain the link.
struct WindowGrant {
    xcb_window_t window;
    void* context;
    bool (*valid)(void*, xcb_connection_t*, xcb_window_t) noexcept;
};

enum class Observation { idle, baseline, cpu, vulkan, fallback, stale };
struct Sample {
    Observation status;
    // Borrowed until the next call or destruction. Empty on idle/stale.
    std::span<const std::uint8_t> bgra{};
    std::span<const std::uint32_t> changed{};
};

class WindowStream {
public:
    virtual ~WindowStream() = default;
    // Single owner. Idle means no queued damage, never proof of freshness.
    // Force a read for postconditions. Stale is terminal.
    virtual Sample read(bool force) noexcept = 0;
    virtual Size size() const noexcept = 0;
    virtual std::size_t vulkan_bytes() const noexcept = 0;
};

// X11 only. No root capture, input, window search or implicit rebinding.
// Omit the target for adaptive hardware comparison. Explicit nullopt selects CPU.
std::unique_ptr<WindowStream> open_window(WindowGrant);
std::unique_ptr<WindowStream> open_window(WindowGrant, std::optional<VulkanTarget> target);

} // namespace md::graphics::x11
