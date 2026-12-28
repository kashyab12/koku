// Private fixture translation unit. Reuse the pinned implementation's
// lock RAII and format checks without exporting new driver symbols.
#include "metal_surface.mm"
#include "capture.hpp"
#include <array>

namespace pilot {
using namespace md::graphics;
using md::graphics::Size;
using routing::Reading;
using routing::State;
enum class Policy { cpu, legacy, adaptive };

struct Costs {
    struct Window {
        std::array<double, 5> times{};
        unsigned n = 0;
        void add(double us) { times[n++ % times.size()] = us; }
        double median() const {
            auto sorted = times;
            std::sort(sorted.begin(), sorted.end());
            return sorted[2];
        }
    } cpu, gpu;
    unsigned visits = 0;
    bool metal() {
        ++visits;
        if (cpu.n < 5 || gpu.n < 5) return gpu.n <= cpu.n;
        bool prefer = gpu.median() < .95 * cpu.median();
        return visits % 24 ? prefer : !prefer;
    }
};

// Estimate the CPU's early exits from 12 first rows across the image.
// Even if every sample misleads us, the selected comparator fills every tile.
static bool early(Size s, Frame a, Frame b) {
    unsigned hits = 0;
    auto cols = (s.width + 31) / 32;
    auto rows = (s.height + 31) / 32;
    for (unsigned i = 0; i < 12; ++i) {
        auto x = (2*(i%4)+1)*cols/8*32;
        auto y = (2*(i/4)+1)*rows/6*32;
        hits += std::memcmp(a.bgra.data() + y*a.stride + 4*x,
                            b.bgra.data() + y*b.stride + 4*x,
                            4*std::min(32u, s.width-x)) != 0;
    }
    return hits >= 9;
}

class Resident {
    Size size;
    Policy policy;
    SurfaceMetal* device;
    routing::Router legacy;
    Costs costs;
    std::vector<uint32_t> scratch;
    CVPixelBufferRef previous = nullptr;
    uint64_t last = 0;
    State terminal = State::initial;

    Result diff(CVPixelBufferRef next) {
        if (!device) return compare_pixels(size, previous, next, scratch);
        auto cpu = [&] { return compare_pixels(size, previous, next, scratch); };
        bool shared = CVPixelBufferGetIOSurface(previous) && CVPixelBufferGetIOSurface(next);
        if (policy == Policy::legacy)
            return legacy.compare({shared ? routing::Storage::shared : routing::Storage::host, 0, 0},
                scratch, shared, cpu,
                [&] { return device->compare_pixels(previous, next, scratch); });
        if (!shared || size.width * size.height < 512*512) return cpu();

        using Clock = std::chrono::steady_clock;
        auto start = Clock::now();
        auto elapsed = [&] {
            return std::chrono::duration<double, std::micro>(Clock::now()-start).count();
        };
        Result result = Result::invalid;
        {
            Read left(previous), right(next);
            Frame a = left.frame(), b = right.frame();
            auto fits = [&](Frame f) {
                return f.stride >= 4*size.width && f.bgra.size() >= 4*size.width &&
                    (f.bgra.size()-4*size.width)/f.stride >= size.height-1;
            };
            if (!fits(a) || !fits(b)) return Result::invalid;
            if (early(size,a,b)) return compare(size,a,b,scratch);
            if (!costs.metal()) result = compare(size,a,b,scratch);
        }
        if (result == Result::cpu) {
            costs.cpu.add(elapsed());
            return result;
        }
        result = device->compare_pixels(previous,next,scratch);
        if (result == Result::accelerated) costs.gpu.add(elapsed());
        else {
            device = nullptr;
            // Only the pure diff can be recomputed, after the GPU fence.
            if (result != Result::fallback)
                return cpu() == Result::cpu ? Result::fallback : Result::invalid;
        }
        return result;
    }

public:
    Resident(Size s, Policy p, SurfaceMetal* gpu)
        : size(s), policy(p), device(p == Policy::cpu ? nullptr : gpu),
          legacy(s), scratch(s.tiles()) {}
    Resident(const Resident&) = delete;
    ~Resident() { CVPixelBufferRelease(previous); }

    // Single owner. Caller supplies immutable frames with independently verified
    // provenance and increasing stamps. The guard must be pure and nonthrowing.
    template<class Guard>
    Reading push(CVPixelBufferRef next, uint64_t stamp, Map out, Guard guard,
                 std::stop_token stop = {}) {
        if (terminal != State::initial) return {terminal};
        if (stop.stop_requested()) return {State::cancelled};
        if (!size.tiles() || out.size() < scratch.size()) return {State::invalid};
        if (!guard() || stamp <= last || !valid(size,next) ||
            (previous && !valid(size,previous))) return {terminal = State::stale};
        auto path = previous ? diff(next) : Result::invalid;
        if (!guard()) return {terminal = State::stale};
        if (stop.stop_requested()) return {terminal = State::cancelled};
        if (previous && path == Result::invalid) return {terminal = State::failed};
        auto old = previous;
        previous = CVPixelBufferRetain(next);
        if (old) std::copy(scratch.begin(), scratch.end(), out.begin());
        last = stamp;
        auto state = old ? State::compared : State::initial;
        CVPixelBufferRelease(old);
        return {state,path,stamp};
    }
};
}
