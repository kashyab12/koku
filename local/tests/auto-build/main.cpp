#include "diff.hpp"
#if defined(KOKU_HAS_METAL) != defined(EXPECT_METAL) || defined(KOKU_HAS_VULKAN) != defined(EXPECT_VULKAN)
#error Unexpected backend definitions
#endif
// Require the selected archive member at link time without opening a device.
#ifdef KOKU_HAS_METAL
auto volatile factory = &md::graphics::make_metal;
#elif defined(KOKU_HAS_VULKAN)
#include "vulkan/diff.hpp"
auto volatile factory = &md::graphics::make_vulkan;
#endif

int main() {
    const std::uint8_t before[4]{}, after[4]{0, 0, 0, 255};
    std::uint32_t map[1]{};
    auto result = md::graphics::compare({1, 1}, {before, 4}, {after, 4}, map);
    return result == md::graphics::Result::cpu && map[0] == 1 ? 0 : 1;
}
