#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string_view>
#include <vector>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#undef VK_NO_PROTOTYPES

#define REQUIRE(x) do { if (!(x)) { std::fprintf(stderr, "FAIL line %d\n", __LINE__); std::exit(1); } } while (0)

namespace audit {
unsigned vendor, matches, selections;
bool enumerated;
VkPhysicalDevice expected;

bool eligible(const VkPhysicalDeviceProperties& p) {
    return p.vendorID == vendor && (p.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU ||
                                     p.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU);
}
void inventory(const std::vector<VkPhysicalDevice>& devices, PFN_vkGetPhysicalDeviceProperties get) {
    enumerated = true;
    for (auto gpu : devices) {
        VkPhysicalDeviceProperties p{};
        get(gpu, &p);
        if (eligible(p)) {
            ++matches;
            expected = gpu;
        }
    }
    REQUIRE(matches <= 1);
}
void selected(VkPhysicalDevice gpu, PFN_vkGetPhysicalDeviceProperties get) {
    VkPhysicalDeviceProperties p{};
    get(gpu, &p);
    REQUIRE(matches == 1 && gpu == expected && eligible(p) && ++selections == 1);
    std::printf("selected vendor=%04x type=%d model=%s\n", p.vendorID, int(p.deviceType), p.deviceName);
}
}

#include "observed.inc"

int main(int argc, char** argv) {
    using namespace md::graphics;
    if (argc != 2) return 2;
    std::string_view name(argv[1]);
    if (name != "nvidia" && name != "intel") return 2;
    audit::vendor = name == "nvidia" ? 0x10de : 0x8086;
    constexpr Size size{257, 129};
    auto stream = make_vulkan_stream(size, name == "nvidia" ? VulkanTarget::nvidia : VulkanTarget::intel);
    REQUIRE(audit::enumerated);
    if (!audit::matches) {
        REQUIRE(!stream && !audit::selections);
        std::printf("SKIP no physical %s GPU\n", argv[1]);
        return 77;
    }
    REQUIRE(stream && audit::selections == 1);
    std::vector<uint8_t> a(size.width * size.height * 4, 0x52), b = a;
    std::vector<uint32_t> guard(size.tiles() + 1, 42), map = guard, want = guard;
    REQUIRE(!stream->resident(map) && map == guard);
    b[3] ^= 1;
    b.back() ^= 1;
    REQUIRE(stream->upload(a, b));
    REQUIRE(!stream->resident(Map(map).first(size.tiles() - 1)) && map == guard);
    for (unsigned turn = 0; turn < 48; ++turn) {
        if (turn) {
            a = b;
            if (turn % 3 == 1) {
                for (auto& byte : b) byte ^= 1;
            } else if (turn % 3 == 2) {
                b[(turn * 8191) % b.size()] ^= 128;
            }
        }
        std::fill_n(want.begin(), size.tiles(), 0);
        for (unsigned i = 0; i < a.size(); ++i)
            if (a[i] != b[i])
                want[(i / 4 / size.width / 32) * 9 + i / 4 % size.width / 32] = 1;
        map = guard;
        REQUIRE(turn ? stream->advance(b, map) : stream->resident(map));
        REQUIRE(map == want);
    }
    std::puts("PASS 48 verified GPU maps");
}
