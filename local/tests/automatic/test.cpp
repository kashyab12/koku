#include "automatic.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string_view>
#include <vector>

using namespace md::graphics;
using Image = std::vector<std::uint8_t>;
using Words = std::vector<std::uint32_t>;

static void check(bool ok) {
    if (!ok) std::abort();
}

static unsigned run(Automatic& stream, Size size, unsigned calls, bool dense) {
    Image a(size.width * size.height * 4), b(a);
    Words expected(size.tiles() + 1, 42), map(expected);
    unsigned accelerated = 0, fallback = 0;
    using Clock = std::chrono::steady_clock;
    using Time = std::chrono::duration<double, std::micro>;
    Time cpu{}, gpu{}, first{};
    for (unsigned i = 0; i < calls; ++i) {
        // Neither original is guaranteed to match the last call's output.
        std::fill(a.begin(), a.end(), i);
        std::fill(b.begin(), b.end(), dense ? i + 1 : i);
        b[(i * 7919) % b.size()] ^= 128;
        b.back() ^= 64;
        const auto stride = size.width * 4;
        check(compare(size, {a, stride}, {b, stride}, expected) == Result::cpu);
        std::fill_n(map.begin(), size.tiles(), 7);
        auto start = Clock::now();
        auto path = stream.compare(size, a, b, map);
        Time elapsed = Clock::now() - start;
        check(path != Result::invalid && map == expected);
        if (i < 3) check(path == Result::cpu);
        if (path == Result::accelerated) {
            if (!accelerated++) first = elapsed;
            else gpu += elapsed;
        } else {
            cpu += elapsed;
            fallback += path == Result::fallback;
        }
    }
    std::printf("%ux%u %s calls=%u accelerated=%u fallback=%u mean_cpu_us=%.1f "
                "first_gpu_us=%.1f mean_later_gpu_us=%.1f\n",
                size.width, size.height, dense ? "dense" : "sparse", calls, accelerated,
                fallback, cpu.count() / (calls - accelerated), first.count(),
                accelerated > 1 ? gpu.count() / (accelerated - 1) : 0);
    return accelerated;
}

int main(int argc, char** argv) {
    Automatic frames;
    Size size{1921, 1081};
    Image a(size.width * size.height * 4);
    Words map(size.tiles(), 99);
    auto invalid = [&](Size s, Automatic::Pixels before, Automatic::Pixels after, Map out) {
        check(frames.compare(s, before, after, out) == Result::invalid);
        check(map == Words(size.tiles(), 99));
    };
    invalid({}, a, a, map);
    invalid({8193, 1}, a, a, map);
    invalid(size, Automatic::Pixels(a).subspan(1), a, map);
    invalid(size, a, a, Map(map).subspan(1));
    invalid({1920, 1080}, a, a, map);
    check(!run(frames, {33, 17}, 40, false));
    check(!run(frames, {3840, 2160}, 1, false));
    auto hits = run(frames, {3839, 2159}, 64, false);
    hits += run(frames, size, 64, false);
    hits += run(frames, {size.height, size.width}, 64, true);
    std::stop_source stop;
    stop.request_stop();
    check(frames.compare(size, a, a, map, stop.get_token()) == Result::invalid);
    invalid(size, a, a, map);
    Automatic other;
    std::stop_source live;
    check(other.compare(size, a, a, map, live.get_token()) == Result::cpu);
    check(map == Words(size.tiles(), 0));
    other.cancel();
    check(other.compare(size, a, a, map) == Result::invalid);
    if (argc > 1) check(hits ? std::string_view(argv[1]) == "gpu" :
                               std::string_view(argv[1]) == "cpu");
}
