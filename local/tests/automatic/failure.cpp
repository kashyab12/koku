// Link this test in place of the Vulkan implementation. Simulate pressure,
// a lost device and a stop during dispatch without depending on a driver.
#include "automatic.hpp"
#include "vulkan/sessions.hpp"
#include <cstdlib>

using namespace md::graphics;

static void check(bool ok) {
    if (!ok) std::abort();
}

static unsigned budgets, probes;
static std::stop_source stop;

namespace md::graphics {
struct VulkanBudget::State {};
VulkanBudget::VulkanBudget(Usage limits, VulkanTarget target) {
    check(target == VulkanTarget::hardware && limits.workspaces && limits.bytes);
    ++budgets;
}
VulkanSession::~VulkanSession() = default;
Result VulkanSession::compare(Size size, Pixels a, Pixels b, Map map, std::stop_token) {
    ++probes;
    auto row = size.width * 4;
    check(graphics::compare(size, {a, row}, {b, row}, map) == Result::cpu);
    if (probes == 1) return Result::cpu;
    if (probes == 2) return Result::fallback;
    stop.request_stop();
    return Result::accelerated;
}
} // namespace md::graphics

int main() {
    Automatic frames, sibling;
    Size size{1536, 1024};
    std::vector<std::uint8_t> a(size.width * size.height * 4);
    std::vector<std::uint32_t> map(size.tiles(), 9);
    for (unsigned i = 0; i < 10; ++i)
        check(frames.compare({1, 1}, Automatic::Pixels(a).first(4),
                             Automatic::Pixels(a).first(4), map) == Result::cpu);
    for (unsigned i = 0; i < 3; ++i)
        check(frames.compare(size, a, a, map) == Result::cpu);
    check(!budgets && !probes);
    check(frames.compare(size, a, a, map) == Result::cpu && probes == 1);
    for (unsigned i = 0; i < 32; ++i)
        check(frames.compare(size, a, a, map) == Result::cpu && probes == 1);
    map.back() = 9;
    check(frames.compare(size, a, a, map) == Result::fallback && probes == 2);
    check(map == std::vector<std::uint32_t>(size.tiles(), 0));
    for (unsigned i = 0; i < 8; ++i)
        check(frames.compare({1024, 1536}, a, a, map) == Result::cpu && probes == 2);
    for (unsigned i = 0; i < 3; ++i)
        check(sibling.compare(size, a, a, map) == Result::cpu);
    map.back() = 9;
    check(sibling.compare(size, a, a, map, stop.get_token()) == Result::invalid);
    check(sibling.compare(size, a, a, map) == Result::invalid);
    check(map.back() == 9 && budgets == 1 && probes == 3);
}
