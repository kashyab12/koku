#pragma once

#include "diff.hpp"
#include <algorithm>
#include <chrono>
#include <stop_token>
#include <utility>
#include <vector>

namespace md::graphics::routing {

enum class Storage { host, shared, device };

// Transfer estimates are in bytes/ns. Include map return and staging where applicable.
struct Cost {
    Storage storage;
    std::size_t cpu_bytes, gpu_bytes;
    double bandwidth = 12;
};

// Single owner, one fixed size per stream. Only the comparison is timed.
// A dirty fraction is a prediction for scheduling, never permission to skip a tile.
class Router {
    struct Mean {
        double ns = 0;
        unsigned count = 0;
        void add(double elapsed) {
            if (!count) ns = elapsed;
            else if (count < 3) ns = std::min(ns, elapsed); // tolerate first-use setup
            else ns = ns * .75 + elapsed * .25;
            if (count < 3) ++count;
        }
    };
    struct History {
        Mean cpu, gpu;
        unsigned visits = 0;
    };
    History samples[3][2]{};
    Size size;
    bool dense = false, retired = false;

public:
    explicit Router(Size s) : size(s) {}

    template<class Cpu, class Gpu>
    Result compare(Cost cost, Map out, bool available, Cpu cpu, Gpu gpu) {
        const auto count = size.tiles();
        auto index = static_cast<unsigned>(cost.storage);
        if (!count || out.size() < count || index >= 3 || !(cost.bandwidth > 0))
            return Result::invalid;
        auto& h = samples[index][dense];
        // Cold estimates only. Observed times already include the transfers.
        const double bytes = double(size.width) * size.height * 8;
        double host = bytes / (dense ? 120 : 18) + cost.cpu_bytes / cost.bandwidth;
        double device = 150000 + bytes / 100 + cost.gpu_bytes / cost.bandwidth;
        bool use = device < host;
        if (available && !retired) {
            if (h.cpu.count == 3 && h.gpu.count == 3) {
                use = h.gpu.ns < h.cpu.ns * .95;
                unsigned interval = std::max(h.cpu.ns, h.gpu.ns) >
                                    4 * std::min(h.cpu.ns, h.gpu.ns) ? 128 : 32;
                if (h.visits % interval == interval - 1) use = !use;
            } else if (h.cpu.count != h.gpu.count) {
                use = h.cpu.count > h.gpu.count;
            }
            ++h.visits;
        } else use = false;

        using Clock = std::chrono::steady_clock;
        auto start = Clock::now();
        auto result = use ? gpu() : cpu();
        if (use && result == Result::invalid) {
            if (cpu() == Result::cpu) result = Result::fallback;
        }
        auto elapsed = std::chrono::duration<double, std::nano>(Clock::now() - start).count();
        if (result == Result::invalid) return result;
        if (result == Result::fallback) retired = true;
        else (result == Result::cpu ? h.cpu : h.gpu).add(std::max(1., elapsed));

        // Weight partial edge tiles by visible area.
        unsigned changed = 0;
        auto p = out.begin();
        for (unsigned y = 0; y < size.height; y += tile)
            for (unsigned x = 0; x < size.width; x += tile)
                if (*p++) changed += std::min(tile, size.width - x) * std::min(tile, size.height - y);
        dense = changed * 4 >= size.width * size.height;
        return result;
    }
};

enum class State { initial, compared, pending, stale, cancelled, failed, invalid };
struct Reading {
    State state;
    Result path = Result::invalid;
    uint64_t stamp = 0;
};

struct Request {
    uint64_t after = 0; // exclusive native fence
    unsigned sequence = 0; // Windows producer stamp
    std::chrono::milliseconds wait{0}; // macOS only
};

struct Stream {
    virtual ~Stream() = default;
    virtual Size size() const noexcept = 0;
    virtual Reading read(Request, Map, std::stop_token = {}) = 0;
};

// The source keeps immutable originals and owns native freshness checks.
// Cancellation after acquisition discards the session, since its baseline
// may already have advanced. Never publish a partial or rejected map.
template<class Source>
std::unique_ptr<Stream> wrap(Size size, Source source) {
    class Adapter final : public Stream {
        Size extent;
        Source next;
        std::vector<uint32_t> scratch;
        State terminal = State::initial;
        uint64_t last = 0;
    public:
        Adapter(Size s, Source src) : extent(s), next(std::move(src)), scratch(s.tiles()) {}
        Size size() const noexcept override { return extent; }
        Reading read(Request request, Map out, std::stop_token stop) override {
            if (terminal != State::initial) return {terminal};
            if (stop.stop_requested()) return {State::cancelled};
            if (out.size() < scratch.size()) return {State::invalid};
            request.after = std::max(last, request.after);
            terminal = State::failed; // fail closed even if the source throws
            Reading r = next(request, Map(scratch), stop);
            if (stop.stop_requested()) r = {State::cancelled};
            if (r.state == State::stale || r.state == State::failed || r.state == State::cancelled)
                return {terminal = r.state};
            if (r.state == State::initial || r.state == State::compared) {
                if (r.stamp <= request.after || (r.state == State::initial) != (last == 0))
                    return {terminal = State::stale};
                if (last) {
                    if (r.path == Result::invalid) return {State::failed};
                    std::copy(scratch.begin(), scratch.end(), out.begin());
                }
                last = r.stamp;
            }
            terminal = State::initial;
            return r;
        }
    };
    if (!size.tiles()) return {};
    return std::make_unique<Adapter>(size, std::move(source));
}
} // namespace md::graphics::routing
