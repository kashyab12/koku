#include "diff.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <string_view>
#include <sys/resource.h>
#include <vector>

using namespace md::graphics;
using Clock = std::chrono::steady_clock;
using Image = std::vector<std::uint8_t>;
using Words = std::vector<std::uint32_t>;

static void require(bool ok) {
    if (!ok) {
        std::fputs("failed benchmark check\n", stderr);
        std::exit(2);
    }
}

struct Usage {
    long cpu_us, peak_bytes;
};

static Usage usage() {
    rusage u{};
    require(!getrusage(RUSAGE_SELF, &u));
    return {(u.ru_utime.tv_sec + u.ru_stime.tv_sec) * 1000000L +
            u.ru_utime.tv_usec + u.ru_stime.tv_usec, u.ru_maxrss};
}

struct Samples {
    std::array<double, 24> wall{}, cpu{};
    void report(const char* name, Size size, unsigned density, std::size_t buffers) {
        std::sort(wall.begin(), wall.end());
        std::sort(cpu.begin(), cpu.end());
        std::printf("%s,%u,%u,%u,%.2f,%.2f,%.0f,%.0f,%ld,%zu\n",
                    name, size.width, size.height, density, wall[11], wall[22],
                    cpu[11], cpu[22], usage().peak_bytes, buffers);
    }
};

static void run(Size size, std::string_view mode) {
    const auto row = 4 * size.width;
    Image a(row * size.height), b(a.size());
    unsigned seed = 42;
    for (auto& byte : a) {
        seed = seed * 1664525 + 1013904223;
        byte = seed >> 24;
    }
    Words out(size.tiles()), expected(out.size());
    std::unique_ptr<Workspace> gpu;
    for (unsigned density : {10u, 0u, 100u}) {
        b = a;
        std::fill(expected.begin(), expected.end(), 0);
        for (unsigned y = 0; y < size.height; ++y) {
            for (unsigned x = 0; x < size.width; ++x) {
                auto t = (y / 32) * ((size.width + 31) / 32) + x / 32;
                if (density == 100 || (density == 10 && t % 10 == 0 &&
                    (x % 32 == 31 || x + 1 == size.width) &&
                    (y % 32 == 31 || y + 1 == size.height))) {
                    b[y * row + x * 4 + 3] ^= 1;
                    expected[t] = 1;
                }
            }
        }

        Samples samples;
        for (int i = -1; i < 24; ++i) {
            std::fill(out.begin(), out.end(), 2);
            auto prior = usage();
            auto start = Clock::now();
            if (mode == "cpu") {
                require(compare(size, {a, row}, {b, row}, out) == Result::cpu);
            } else {
                if (!gpu) gpu = make_metal(size);
                require(bool(gpu));
                if (mode == "copy" || i == -1) {
                    std::memcpy(gpu->before().data(), a.data(), a.size());
                    std::memcpy(gpu->after().data(), b.data(), b.size());
                }
                require(gpu->compare(out) == Result::accelerated);
            }
            double wall = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
            auto after = usage();
            require(out == expected);
            if (i >= 0) {
                samples.wall[i] = wall;
                samples.cpu[i] = after.cpu_us - prior.cpu_us;
            } else if (density == 10) {
                std::fprintf(stderr, "first %s %u x %u %.2f us\n",
                             mode.data(), size.width, size.height, wall);
            }
        }
        samples.report(mode.data(), size, density, gpu ? gpu->buffer_bytes() : 0);
    }
}

int main(int argc, char** argv) {
    require(argc == 3);
    std::string_view mode(argv[1]), width(argv[2]);
    require(mode == "cpu" || mode == "direct" || mode == "copy");
    for (Size s : {Size{127, 97}, Size{1920, 1080}, Size{3840, 2160}}) {
        if (std::to_string(s.width) == width) {
            run(s, mode);
            return 0;
        }
    }
    return 2;
}
