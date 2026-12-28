#include "vulkan/sessions.hpp"

#include <algorithm>
#include <barrier>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <ctime>
#include <thread>

using namespace md::graphics;
using Image = std::vector<std::uint8_t>;
using Words = std::vector<std::uint32_t>;
constexpr auto software = VulkanTarget::software;


static void concurrent() {
    constexpr Size size{641, 479};
    constexpr unsigned owners = 6;
    VulkanBudget budget({3, 12 << 20}, software);
    std::barrier gate(owners);
    std::vector<std::jthread> threads;
    for (unsigned id = 0; id < owners; ++id) {
        threads.emplace_back([&, id, shared = budget] {
            const auto row = size.width * 4;
            Image a(row * size.height, id), b;
            Words ref(size.tiles()), out(size.tiles() + 1, 7);
            VulkanSession stream(shared);
            gate.arrive_and_wait();
            const bool admitted = stream.prepare(size);
            gate.arrive_and_wait();
            assert(shared.usage().workspaces == 3 && shared.usage().bytes <= 12 << 20);
            for (unsigned i = 0; i < 64; ++i) {
                b = a;
                if (i % 4) b[(i * 7331 + id * 41113) % b.size()] ^= 1;
                if (i % 5 == 0) b.back() ^= 128;
                assert(compare(size, {a, row}, {b, row}, ref) == Result::cpu);
                auto path = i % 13 ? stream.advance(size, a, b, out) : stream.compare(size, a, b, out);
                assert(path == (admitted ? Result::accelerated : Result::cpu));
                assert(std::equal(ref.begin(), ref.end(), out.begin()) && out.back() == 7);
                a.swap(b);
            }
            gate.arrive_and_wait();
            if (admitted) stream.cancel();
            gate.arrive_and_wait();
            assert(stream.prepare(size) != admitted);
        });
    }
    threads.clear();
    assert(!budget.usage().bytes && !budget.usage().workspaces);
    std::puts("6 concurrent owners, 192 software Vulkan and 192 CPU maps matched, slots reclaimed");
}

template<class F>
static void measure(const char* label, int n, F fn) {
    using Clock = std::chrono::steady_clock;
    auto start = Clock::now();
    auto cpu = std::clock();
    for (int i = 0; i < n; ++i) fn();
    auto cost = 1e6 * (std::clock() - cpu) / CLOCKS_PER_SEC;
    auto wall = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
    std::printf("%s n=%d mean us wall=%.4f process_cpu=%.4f\n", label, n, wall/n, cost/n);
}

static void bench() {
    constexpr Size size{1280, 720};
    constexpr auto row = size.width * 4;
    Image a(row * size.height), b = a;
    b.back() = 1;
    Words map(size.tiles());
    VulkanBudget budget({2, 32 << 20}, software);
    VulkanSession first(budget), second(budget);
    measure("first prepare", 1, [&] { assert(first.prepare(size)); });
    const auto bytes = budget.usage().bytes;
    measure("second prepare", 1, [&] { assert(second.prepare(size)); });
    assert(bytes * 2 == budget.usage().bytes);
    std::printf("1280x720 bytes per workspace=%zu total=%zu\n", bytes, budget.usage().bytes);
    measure("reuse prepare", 100000, [&] { assert(second.prepare(size)); });
    auto pair = [&] { assert(first.compare(size, a, b, map) == Result::accelerated); };
    measure("first dispatch with uploads", 1, pair);
    measure("warm pair", 100, pair);
    measure("warm advance", 100, [&] {
        assert(first.advance(size, b, a, map) == Result::accelerated && map.back());
        a.swap(b);
    });
    measure("direct CPU", 100, [&] {
        assert(compare(size, {a, row}, {b, row}, map) == Result::cpu && map.back());
    });
    VulkanBudget limited({2, bytes}, software);
    VulkanSession one(limited), two(limited);
    assert(one.prepare(size) && !two.prepare(size));
    one.cancel();
    assert(two.advance(size, a, b, map) == Result::accelerated && map.back());
    assert(two.advance({720, 1280}, b, b, map) == Result::accelerated && map == Words(map.size()));
    std::stop_source stop;
    stop.request_stop();
    assert(two.compare(size, a, b, map, stop.get_token()) == Result::invalid);
    assert(!limited.usage().bytes && !two.prepare(size) && map == Words(map.size()));
}

int main() {
    bench();
    concurrent();
}
