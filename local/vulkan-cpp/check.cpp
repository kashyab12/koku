#include "../../graphics/vulkan/diff.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string_view>
#include <vector>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif

using namespace md::graphics;
using Image = std::vector<std::uint8_t>;
using Words = std::vector<std::uint32_t>;
using Clock = std::chrono::steady_clock;

static void check(bool ok) {
    if (!ok) {
        std::fputs("tile comparison check failed\n", stderr);
        std::exit(1);
    }
}

struct Usage {
    double cpu_us, cycles;
    std::size_t peak_bytes;
};

static Usage usage() {
#ifdef _WIN32
    auto process = GetCurrentProcess();
    PROCESS_MEMORY_COUNTERS memory{};
    FILETIME created, exited, kernel, user;
    check(GetProcessMemoryInfo(process, &memory, sizeof(memory)) &&
          GetProcessTimes(process, &created, &exited, &kernel, &user));
    auto ticks = [](FILETIME t) {
        return (std::uint64_t(t.dwHighDateTime) << 32) | t.dwLowDateTime;
    };
    ULONG64 cycles;
    check(QueryProcessCycleTime(process, &cycles));
    return {(ticks(kernel) + ticks(user)) / 10.0, double(cycles), memory.PeakWorkingSetSize};
#else
    rusage u{};
    check(!getrusage(RUSAGE_SELF, &u));
    return {(u.ru_utime.tv_sec + u.ru_stime.tv_sec) * 1e6 +
            u.ru_utime.tv_usec + u.ru_stime.tv_usec, -1, std::size_t(u.ru_maxrss) * 1024};
#endif
}

static std::unique_ptr<VulkanPair> create(Size size) {
    auto gpu = make_vulkan(size);
    if (!gpu) {
        std::fputs("Vulkan unavailable or incompatible, use CPU compare\n", stderr);
        std::exit(77);
    }
    return gpu;
}

static void verify(Size size) {
    auto gpu = create(size);
    const auto row = size.width * 4;
    Image a(row * size.height), b(a.size());
    Words out(size.tiles() + 1, 9), expected = out;
    check(!gpu->resident(out) && out == expected);
    check(gpu->compare(a, b, Map(out).first(size.tiles() - 1)) == Result::invalid && out == expected);
    check(!gpu->upload(a, {}) && !gpu->resident(out));
    unsigned seed = 42;
    for (unsigned round = 0; round < 40; ++round) {
        for (auto& byte : a) {
            seed = seed * 1664525 + 1013904223;
            byte = seed >> 24;
        }
        b = a;
        if (round == 0) b.back() ^= 1;
        if (round == 1) for (auto& byte : b) byte ^= 255;
        if (round > 2) {
            for (unsigned i = 0; i < round; ++i) {
                seed = seed * 1664525 + 1013904223;
                b[seed % b.size()] ^= 1;
            }
        }
        check(compare(size, {a, row}, {b, row}, expected) == Result::cpu);
        check(gpu->compare(a, b, out) == Result::accelerated && out == expected);
        std::fill_n(out.begin(), size.tiles(), 2);
        check(gpu->resident(out) && out == expected);
    }
}

static void measure(std::string_view mode, unsigned density) {
    constexpr Size size{3840, 2160};
    constexpr unsigned row = size.width * 4;
    Image a(row * size.height);
    unsigned seed = 42;
    for (auto& byte : a) {
        seed = seed * 1664525 + 1013904223;
        byte = seed >> 24;
    }
    auto b = a;
    for (unsigned y = 0; y < size.height; ++y) {
        for (unsigned x = 0; x < size.width; ++x) {
            auto index = (y / tile) * (size.width / tile) + x / tile;
            if (density == 100 || (density == 10 && index % 10 == 0 &&
                x % tile == tile - 1 && (y % tile == tile - 1 || y + 1 == size.height)))
                b[y * row + x * 4 + 3] ^= 1;
        }
    }
    Words expected(size.tiles()), out(size.tiles());
    check(compare(size, {a, row}, {b, row}, expected) == Result::cpu);
    auto start = Clock::now();
    auto gpu = mode == "cpu" ? nullptr : create(size);
    if (mode == "resident") check(gpu->upload(a, b));
    auto run = [&] {
        if (mode == "upload") check(gpu->compare(a, b, out) == Result::accelerated);
        else if (gpu) check(gpu->resident(out));
        else check(compare(size, {a, row}, {b, row}, out) == Result::cpu);
    };
    auto elapsed = [](auto from) {
        return std::chrono::duration<double, std::micro>(Clock::now() - from).count();
    };
    run();
    auto first = elapsed(start);
    check(out == expected);
    std::array<double, 200> wall;
    auto prior = usage();
    for (auto& us : wall) {
        std::fill(out.begin(), out.end(), 2);
        start = Clock::now();
        run();
        us = elapsed(start);
        check(out == expected);
    }
    auto end = usage();
    std::sort(wall.begin(), wall.end());
    std::printf("%s,%u,%.1f,%.1f,%.1f,%.1f,%.0f,%zu,%zu\n", mode.data(), density, first,
                wall[99], wall[189], (end.cpu_us - prior.cpu_us) / wall.size(),
                end.cycles < 0 ? -1 : (end.cycles - prior.cycles) / wall.size(),
                end.peak_bytes, gpu ? gpu->buffer_bytes() : 0);
}

class FailedDispatch final : public VulkanPair {
public:
    FailedDispatch() : VulkanPair({33, 1}) {}
    bool upload(std::span<const std::uint8_t>, std::span<const std::uint8_t>) noexcept override {
        return true;
    }
    bool resident(Map) noexcept override { return false; }
    std::size_t buffer_bytes() const noexcept override { return 0; }
};

int main(int argc, char** argv) {
    if (argc == 1) {
        Image a(132), b(132);
        b.back() = 1;
        Words out(3, 9);
        check(FailedDispatch{}.compare(a, b, out) == Result::fallback && out == Words{0, 1, 9});
        check(!make_vulkan({0, 1}) && !make_vulkan({8192, 1025}));
        for (Size size : {Size{1, 1}, {32, 32}, {33, 65}, {8192, 1}, {1, 8192}, {641, 479}})
            verify(size);
        std::puts("480 Vulkan comparisons passed");
        return 0;
    }
    if (argc != 3) return 2;
    std::string_view mode = argv[1], density = argv[2];
    if (mode != "cpu" && mode != "resident" && mode != "upload") return 2;
    if (density != "0" && density != "10" && density != "100") return 2;
    measure(mode, std::atoi(argv[2]));
}
