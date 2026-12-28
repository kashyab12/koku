#include "automatic.hpp"
#include "capture.hpp"
#include <optional>

#ifndef KOKU_HAS_METAL
#define KOKU_HAS_METAL 0
#endif
#ifndef KOKU_HAS_VULKAN
#define KOKU_HAS_VULKAN 0
#endif

#if KOKU_HAS_METAL
#include "metal_sessions.hpp"
#elif KOKU_HAS_VULKAN
#include "vulkan/sessions.hpp"
#endif

namespace md::graphics {

#if KOKU_HAS_METAL || KOKU_HAS_VULKAN
namespace {
#if KOKU_HAS_METAL
using Budget = MetalBudget;
using Session = MetalSession;
#else
using Budget = VulkanBudget;
using Session = VulkanSession;
#endif

const Budget& shared_budget() {
    // The budget also caches device initialization failures across streams.
    static const Budget budget({4, 256u << 20});
    return budget;
}
} // namespace

struct Automatic::Route {
    Size size;
    routing::Router router;
    std::optional<Session> session;
    unsigned remaining = 3;

    explicit Route(Size extent) : size(extent), router(extent) {}
};
#else
struct Automatic::Route {};
#endif

Automatic::Automatic() noexcept = default;
Automatic::~Automatic() = default;

void Automatic::cancel() noexcept {
    cancelled_ = true;
    route_.reset();
    std::vector<std::uint32_t>().swap(scratch_);
}

Result Automatic::compare(Size size, Pixels a, Pixels b, Map out, std::stop_token stop) {
    if (stop.stop_requested()) cancel();
    const auto count = size.tiles();
    const auto stride = size.width * 4;
    const auto bytes = stride * size.height;
    if (cancelled_ || !count || out.size() < count || a.size() != bytes || b.size() != bytes)
        return Result::invalid;

    Map map = out.first(count);
    const bool staged = stop.stop_possible();
    if (staged) {
        scratch_.resize(count);
        map = scratch_;
    }
    auto cpu = [&] {
        if (stop.stop_requested()) return Result::invalid;
        return graphics::compare(size, {a, stride}, {b, stride}, map);
    };

    Result result;
#if KOKU_HAS_METAL || KOKU_HAS_VULKAN
    if (route_ && (route_->size.width != size.width || route_->size.height != size.height))
        route_.reset();
    // Below one megapixel, even scanning both frames at 50 GB/s takes
    // about the router's fixed dispatch estimate, before any staging.
    if (!retired_ && bytes >= 4 * 1024 * 1024) {
        if (!route_) route_ = std::make_unique<Route>(size);
        auto& route = *route_;
        const bool ready = !route.remaining;
        if (!ready) --route.remaining;
        auto gpu = [&] {
            if (!route.session) route.session.emplace(shared_budget());
            // Always upload both originals. CPU visits and unrelated pairs
            // break any assumption about the device's previous frame.
            auto path = route.session->compare(size, a, b, map, stop);
            if (path == Result::cpu) route.remaining = 32; // budget pressure
            return path;
        };
        routing::Cost cost{routing::Storage::host, 0, 2 * bytes + map.size_bytes()};
        result = route.router.compare(cost, map, ready, cpu, gpu);
        if (result == Result::fallback) {
            retired_ = true;
            route_.reset();
        }
    } else
#endif
    {
        result = cpu();
    }

    if (stop.stop_requested()) {
        cancel();
        return Result::invalid;
    }
    if (staged && result != Result::invalid)
        std::copy(map.begin(), map.end(), out.begin());
    return result;
}

} // namespace md::graphics
