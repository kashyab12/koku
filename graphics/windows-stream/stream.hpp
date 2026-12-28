#pragma once
#include "../diff.hpp"
#include <stop_token>
struct IDXGISwapChain;

namespace md::graphics::windows {
enum class Source { backBuffer, compositor };
enum class Status { cpu, vulkan, pending, stale, cancelled, invalid, lost };

// Owner-thread only. The producer owns this swap chain and dedicates the
// first and last client pixels to opaque RGB sequence and its complement.
struct Stream {
    virtual ~Stream() = default;
    virtual Size size() const noexcept = 0;
    virtual Status next(unsigned sequence, Map, std::stop_token = {}) noexcept = 0;
};

// Borderless, unscaled client. Clip a positive region at right/bottom.
// A null result never grants permission to try another source.
// Omit the backend for adaptive comparison. An explicit bool keeps the
// original fixed preference (true tries Vulkan, false uses CPU).
std::unique_ptr<Stream> open(IDXGISwapChain *, Source, unsigned x, unsigned y, Size requested) noexcept;
std::unique_ptr<Stream> open(IDXGISwapChain *, Source, unsigned x, unsigned y, Size requested,
                             bool tryVulkan) noexcept;
} // namespace md::graphics::windows
