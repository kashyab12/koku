#pragma once
#include "diff.hpp"
#include <stop_token>
#include <type_traits>
#include <vector>

namespace md::graphics {

// One budget per group of streams. Limits apply to retained Metal buffers.
class MetalBudget {
public:
    struct Usage {
        std::size_t workspaces = 0, bytes = 0;
    };
    explicit MetalBudget(Usage limits);
    Usage usage() const;
private:
    friend class MetalSession;
    struct State;
    std::shared_ptr<State> state_;
};

// Single owner. A stop request can come from any thread. Cancelled sessions
// are terminal and return invalid without publishing a map.
class MetalSession {
public:
    explicit MetalSession(const MetalBudget& budget) : state_(budget.state_) {}
    ~MetalSession();
    MetalSession(const MetalSession&) = delete;
    MetalSession& operator=(const MetalSession&) = delete;

    // Optional prewarm on the owning worker. False means no GPU workspace.
    bool prepare(Size);
    using Pixels = std::span<const std::uint8_t>;
    Result compare(Size, Pixels before, Pixels after, Map, std::stop_token = {});
    // Fill both buffers once, synchronously. Never retain spans or reenter.
    // No admission means invalid with no producer call. Never replay a failed fill.
    template<class Fill>
    Result produce(Size size, Map out, Fill&& fill, std::stop_token stop = {}) {
        using Buffer = std::span<std::uint8_t>;
        static_assert(std::is_nothrow_invocable_r_v<bool, Fill&, Buffer, Buffer>);
        if (stopped(stop)) return Result::invalid;
        if (out.size() < size.tiles()) {
            release();
            return Result::invalid;
        }
        const bool ready = prepare(size);
        if (stopped(stop) || !ready) return Result::invalid;
        scratch_.resize(size.tiles());
        if (!fill(workspace_->before(), workspace_->after())) {
            cancel();
            return Result::invalid;
        }
        return dispatch(out, stop);
    }
    void cancel() noexcept;

private:
    bool stopped(std::stop_token) noexcept;
    Result dispatch(Map, std::stop_token);
    Result publish(Result, Map, std::stop_token);
    void release() noexcept;
    std::shared_ptr<MetalBudget::State> state_;
    std::unique_ptr<Workspace> workspace_;
    Size size_{};
    std::vector<std::uint32_t> scratch_;
    bool retired_ = false, cancelled_ = false;
};

} // namespace md::graphics
