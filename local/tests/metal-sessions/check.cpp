#include "metal_sessions.hpp"
#include <algorithm>
#include <array>
#include <barrier>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <thread>

using namespace md::graphics;
using Clock = std::chrono::steady_clock;

struct Pair {
    Size size;
    std::vector<uint8_t> a, b;
    std::vector<uint32_t> oracle, out;

    Pair(Size s, unsigned seed)
        : size(s), a(s.width * s.height * 4, seed), b(a),
          oracle(s.tiles()), out(s.tiles() + 1, 7) {
        b.back() ^= 1;
    }

    Result check(MetalSession& session, unsigned step = 0) {
        b[(a.front() * 7919 + step * 13007) % b.size()] ^= 1;
        auto stride = size.width * 4;
        assert(compare(size, {a, stride}, {b, stride}, oracle) == Result::cpu);
        auto result = session.compare(size, a, b, out);
        assert(std::equal(oracle.begin(), oracle.end(), out.begin()) && out.back() == 7);
        return result;
    }
};

int main() {
    Pair hd({1920, 1080}, 1);
    constexpr auto cap = 64u << 20;
    MetalBudget budget({2, cap});
    MetalSession first(budget), second(budget), overflow(budget);
    assert(!budget.usage().workspaces);
    auto measure = [&](MetalSession& s) {
        auto start = Clock::now();
        assert(s.prepare(hd.size));
        auto us = std::chrono::duration<double, std::micro>(Clock::now() - start).count();

        std::printf("prepare_us=%.1f retained_bytes=%zu\n", us, budget.usage().bytes);
    };
    measure(first);
    const auto bytes = budget.usage().bytes;
    assert(bytes >= hd.a.size() * 2 + hd.oracle.size() * 4);
    measure(second);
    assert(budget.usage().bytes == 2 * bytes);
    measure(first);
    assert(hd.check(first) == Result::accelerated);
    std::array<double, 51> gpu{}, cpu{};
    for (unsigned i = 0; i < gpu.size(); ++i) {
        auto start = Clock::now();
        auto runCPU = [&] {
            assert(compare(hd.size, {hd.a, 7680}, {hd.b, 7680}, hd.oracle) == Result::cpu);
        };
        auto runGPU = [&] {
            assert(first.compare(hd.size, hd.a, hd.b, hd.out) == Result::accelerated);
        };
        if (i % 2) runGPU(); else runCPU();
        auto mid = Clock::now();
        if (i % 2) runCPU(); else runGPU();
        auto end = Clock::now();
        (i % 2 ? gpu : cpu)[i] = std::chrono::duration<double, std::micro>(mid-start).count();
        (i % 2 ? cpu : gpu)[i] = std::chrono::duration<double, std::micro>(end-mid).count();
        assert(std::equal(hd.oracle.begin(), hd.oracle.end(), hd.out.begin()));
    }
    std::sort(cpu.begin(), cpu.end());
    std::sort(gpu.begin(), gpu.end());
    std::printf("1080p sparse p50_us cpu=%.1f metal_with_copies=%.1f\n", cpu[25], gpu[25]);
    assert(hd.check(overflow) == Result::cpu);
    std::stop_source stop;
    stop.request_stop();
    auto saved = hd.out;
    assert(first.compare(hd.size, hd.a, hd.b, hd.out, stop.get_token()) == Result::invalid);
    assert(first.compare(hd.size, hd.a, hd.b, hd.out) == Result::invalid);
    assert(hd.out == saved && budget.usage().bytes == bytes);
    assert(hd.check(overflow) == Result::accelerated);
    Pair rotated({1080, 1920}, 2);
    assert(rotated.check(overflow) == Result::accelerated);
    assert(overflow.compare({}, {}, {}, {}) == Result::invalid);
    assert(budget.usage().bytes == bytes);
    assert(second.compare(hd.size, {}, hd.b, hd.out) == Result::invalid);
    assert(!budget.usage().bytes);
    second.cancel();
    assert(!second.prepare(hd.size));
    MetalBudget tight({3, bytes - 1});
    MetalSession denied(tight);
    assert(hd.check(denied) == Result::cpu && !tight.usage().bytes);

    unsigned calls = 0;
    auto fill = [&](auto a, auto b) noexcept {
        ++calls;
        std::copy(hd.a.begin(), hd.a.end(), a.begin());
        std::copy(hd.b.begin(), hd.b.end(), b.begin());
        return true;
    };
    assert(denied.produce(hd.size, hd.out, fill) == Result::invalid && !calls);
    assert(overflow.produce(hd.size, hd.out, fill) == Result::accelerated);
    assert(calls == 1 && std::equal(hd.oracle.begin(), hd.oracle.end(), hd.out.begin()));
    saved = hd.out;
    std::stop_source late;
    assert(overflow.produce(hd.size, hd.out, [&](auto, auto) noexcept {
        late.request_stop();
        return true;
    }, late.get_token()) == Result::invalid);
    assert(hd.out == saved && !budget.usage().bytes);
    MetalSession broken(budget);
    assert(broken.produce(hd.size, hd.out, [](auto, auto) noexcept {
        return false;
    }) == Result::invalid);
    assert(!broken.prepare(hd.size) && hd.out == saved && !budget.usage().workspaces);

    MetalBudget shared({3, cap});
    std::array<std::thread, 8> workers;
    std::barrier sync(8);
    std::array<Result, 8> paths{};
    for (unsigned i = 0; i < workers.size(); ++i) {
        workers[i] = std::thread([&, i] {
            MetalSession session(shared);
            Pair p({641, 359}, i);
            sync.arrive_and_wait();
            for (unsigned n = 0; n < 64; ++n) {
                auto r = p.check(session, n);
                if (!n) paths[i] = r;
                assert(r == paths[i] && (r == Result::cpu || r == Result::accelerated));
                auto usage = shared.usage();
                assert(usage.workspaces <= 3 && usage.bytes <= cap);
            }
            sync.arrive_and_wait();
        });
    }
    for (auto& w : workers) w.join();
    assert(std::count(paths.begin(), paths.end(), Result::accelerated) == 3);
    assert(!shared.usage().workspaces && !shared.usage().bytes);
    std::puts("512 concurrent maps matched CPU, 3 Metal and 5 CPU sessions, zero retained");
}
