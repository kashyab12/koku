#pragma once
#include "diff.hpp"

#include <stop_token>
#include <vector>

namespace md::graphics {

// Copies share one target, device and allocation budget.
class VulkanBudget {
public:
    struct Usage {
        std::size_t workspaces = 0, bytes = 0;
    };
    explicit VulkanBudget(Usage limits, VulkanTarget target = VulkanTarget::hardware);
    Usage usage() const;

private:
    friend class VulkanSession;
    struct State;
    std::shared_ptr<State> state_;
};

// Single owner. Only a stop request may race an operation.
class VulkanSession {
public:
    explicit VulkanSession(const VulkanBudget& budget) : state_(budget.state_) {}
    ~VulkanSession();
    VulkanSession(const VulkanSession&) = delete;
    VulkanSession& operator=(const VulkanSession&) = delete;

    using Pixels = std::span<const std::uint8_t>;
    bool prepare(Size);
    Result compare(Size, Pixels before, Pixels after, Map, std::stop_token = {});
    // Previous must be the last successful after/next at this extent.
    // Supply both originals for fallback. Use compare to start a new sequence.
    Result advance(Size, Pixels previous, Pixels next, Map, std::stop_token = {});
    void cancel() noexcept;

private:
    Result run(bool sequential, Size, Pixels, Pixels, Map, std::stop_token);
    void release() noexcept;
    std::shared_ptr<VulkanBudget::State> state_;
    std::unique_ptr<VulkanStream> stream_;
    std::vector<std::uint32_t> scratch_;
    Size size_{};
    unsigned allocations_ = 0;
    bool seeded_ = false, retired_ = false, cancelled_ = false;
};

} // namespace md::graphics
