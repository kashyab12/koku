// Substitute a blocked Metal setup, with no driver or device required.
#include "automatic.hpp"
#include "metal_sessions.hpp"
#include <atomic>
#include <barrier>
#include <chrono>
#include <cstdlib>
#include <latch>
#include <string_view>
#include <thread>

using namespace md::graphics;
using namespace std::chrono_literals;

static void check(bool ok) {
    if (!ok) std::abort();
}

static std::atomic<unsigned> budgets, setups, probes;
static std::latch entered(1), proceed(1), released(1);
static std::string_view mode;

namespace md::graphics {
struct MetalBudget::State {};
MetalBudget::MetalBudget(Usage limits) {
    check(limits.workspaces == 4 && limits.bytes == (256u << 20));
    check(++budgets == 1);
}
MetalSession::~MetalSession() {
    if (size_.width == 1) released.count_down();
}
bool MetalSession::prepare(Size size) {
    check(size.width == 1 && size.height == 1 && ++setups == 1);
    size_ = size;
    entered.count_down();
    proceed.wait();
    if (mode == "throw") throw std::bad_alloc();
    return mode != "fail";
}
Result MetalSession::compare(Size size, Pixels a, Pixels b, Map map, std::stop_token) {
    check(released.try_wait() && mode == "ready");
    ++probes;
    auto row = size.width * 4;
    check(graphics::compare(size, {a, row}, {b, row}, map) == Result::cpu);
    return Result::fallback;
}
} // namespace md::graphics

int main(int argc, char** argv) {
    check(argc == 2);
    mode = argv[1];
    check(std::atexit([] {
        if (mode == "cold") check(!budgets && !setups);
        else check(budgets == 1 && setups == 1 && released.try_wait());
    }) == 0);

    Size size{1024, 1024};
    std::vector<std::uint8_t> pixels(size.width * size.height * 4);
    std::vector<std::uint32_t> map(size.tiles(), 9);
    Automatic survivor;
    auto pair = [&] { return survivor.compare(size, pixels, pixels, map); };
    auto tiny = Automatic::Pixels(pixels).first(4);
    for (int i = 0; i < 10; ++i)
        check(survivor.compare({1, 1}, tiny, tiny, map) == Result::cpu);
    for (int i = 0; i < 3; ++i) check(pair() == Result::cpu);
    check(!budgets);
    if (mode == "cold") {
        proceed.count_down();
        return 0;
    }

    std::barrier gate(4);
    std::vector<std::thread> streams;
    for (int i = 0; i < 4; ++i) streams.emplace_back([&] {
        Automatic frames;
        auto input = pixels;
        auto output = map;
        for (int j = 0; j < 3; ++j)
            check(frames.compare(size, input, input, output) == Result::cpu);
        gate.arrive_and_wait();
        check(frames.compare(size, input, input, output) == Result::cpu);
        entered.wait();
        output.back() = 9;
        check(frames.compare(size, input, input, output) == Result::cpu && !output.back());
        std::stop_source stop;
        stop.request_stop();
        output.back() = 9;
        check(frames.compare(size, input, input, output, stop.get_token()) == Result::invalid);
        check(frames.compare(size, input, input, output) == Result::invalid && output.back() == 9);
    });
    for (auto& thread : streams) thread.join();
    check(pair() == Result::cpu && !probes);
    if (mode == "exit") {
        // Release at exit, before the shared owner's destructor joins setup.
        check(std::atexit([] { proceed.count_down(); }) == 0);
        return 0;
    }
    proceed.count_down();
    released.wait();
    if (mode == "ready") {
        auto deadline = std::chrono::steady_clock::now() + 5s;
        while (pair() != Result::fallback) check(std::chrono::steady_clock::now() < deadline);
        check(probes == 1 && !map.back());
    }
    for (int i = 0; i < 40; ++i) check(pair() == Result::cpu);
    check(probes == unsigned(mode == "ready"));
}
