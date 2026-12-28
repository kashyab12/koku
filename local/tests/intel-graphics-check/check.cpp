#include "diff.hpp"
#include <algorithm>
#include <cstdio>
#include <string_view>
#include <vector>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#undef VK_NO_PROTOTYPES

namespace audit {
bool software = false, force_stage = false, enumerated = false, eligible = false;
bool accepted = false;
unsigned mask = 0;

constexpr bool matches(VkPhysicalDeviceType type, unsigned vendor, bool cpu) {
    if (cpu) return type == VK_PHYSICAL_DEVICE_TYPE_CPU;
    return vendor == 0x8086 && (type == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
                               type == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU);
}
static_assert(matches(VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU, 0x8086, false));
static_assert(matches(VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU, 0x8086, false));
static_assert(!matches(VK_PHYSICAL_DEVICE_TYPE_CPU, 0x8086, false));
static_assert(!matches(VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU, 0x8086, false));
static_assert(!matches(VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU, 0x1002, false));

void identify(const char* event, const VkPhysicalDeviceProperties& p) {
    std::printf("%s name=\"%s\" type=%u vendor=%#x device=%#x driver=%#x api=%u.%u.%u\n",
                event, p.deviceName, unsigned(p.deviceType), p.vendorID, p.deviceID,
                p.driverVersion, VK_VERSION_MAJOR(p.apiVersion), VK_VERSION_MINOR(p.apiVersion),
                VK_VERSION_PATCH(p.apiVersion));
}

void inventory(const std::vector<VkPhysicalDevice>& devices, PFN_vkGetPhysicalDeviceProperties get) {
    enumerated = true;
    for (auto gpu : devices) {
        VkPhysicalDeviceProperties p{};
        get(gpu, &p);
        identify("available", p);
        eligible |= matches(p.deviceType, p.vendorID, software);
    }
}

void selected(const VkPhysicalDeviceProperties& p, unsigned staged) {
    identify("selected", p);
    mask = staged;
    accepted = matches(p.deviceType, p.vendorID, software) && (!force_stage || mask == 3);
    std::printf("staged_mask=%u\n", mask);
}
} // namespace audit

#include "observed.inc"

namespace {
using namespace md::graphics;
using Pixels = std::vector<std::uint8_t>;
using Tiles = std::vector<std::uint32_t>;
constexpr unsigned guard = 0xdeadbeef;
unsigned checks = 0;

bool exercise(VulkanStream& stream, Size size) {
    const unsigned stride = size.width * 4;
    Pixels previous(stride * size.height);
    for (unsigned i = 0; i < previous.size(); ++i)
        previous[i] = static_cast<std::uint8_t>(i * 37 + i / 71);
    Tiles actual(size.tiles() + 2, guard), expected = actual;
    Map out = Map(actual).subspan(1, size.tiles());
    Map oracle = Map(expected).subspan(1, size.tiles());
    if (stream.resident(out) || stream.advance(previous, out) || actual != expected) return false;

    for (unsigned step = 0; step < 10; ++step) {
        Pixels next = previous;
        switch (step) {
        case 0: case 3: case 8: break;
        case 1: next.back() ^= 1; break;
        case 2: next.front() ^= 128; break;
        case 4: case 9:
            for (auto& byte : next) byte ^= 255;
            break;
        default:
            for (unsigned y = step; y < size.height; y += 63)
                for (unsigned x = 31; x < size.width; x += 65)
                    next[y * stride + x * 4 + step % 4] ^= 4;
            break;
        }
        if (compare(size, {previous, stride}, {next, stride}, oracle) != Result::cpu) return false;
        std::fill(out.begin(), out.end(), guard);
        const Tiles untouched = actual;
        const auto short_map = out.first(out.size() - 1);
        if (step == 0 || step == 6) {
            if (!stream.upload(previous, next) || stream.resident(short_map) ||
                actual != untouched || !stream.resident(out)) return false;
        } else if (stream.advance(next, short_map) || actual != untouched ||
                   !stream.advance(next, out)) return false;
        if (actual != expected) {
            std::printf("mismatch step=%u slot=%zu\n", step,
                        std::size_t(std::mismatch(actual.begin(), actual.end(), expected.begin()).first -
                                    actual.begin()));
            return false;
        }
        std::fill(out.begin(), out.end(), guard);
        if (!stream.resident(out) || actual != expected) return false;
        checks += 2;
        previous.swap(next);
    }
    return true;
}

int run() {
    const auto target = audit::software ? VulkanTarget::software : VulkanTarget::intel;
    unsigned mapped = 0, staged = 0;
    for (bool force : {false, true}) {
        audit::force_stage = force;
        for (Size size : {Size{1, 1}, Size{257, 129}, Size{1920, 1080}}) {
            audit::enumerated = audit::eligible = audit::accepted = false;
            std::printf("extent=%ux%u policy=%s\n", size.width, size.height, force ? "force-stage" : "sdk");
            auto stream = make_vulkan_stream(size, target);
            if (!stream && !checks && audit::enumerated && !audit::eligible) return 77;
            if (!stream || !audit::accepted || !exercise(*stream, size)) return 1;
            if (audit::mask == 0) ++mapped;
            if (audit::mask == 3) ++staged;
        }
    }
    std::printf("mapped_pairs=%u staged_pairs=%u mixed_pairs=%u\n", mapped, staged, 6 - mapped - staged);
    if (!mapped) std::puts("SKIP mapped coverage (SDK chose staging)");
    return 0;
}
} // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::string_view(argv[1]) == "--software") audit::software = true;
    else if (argc != 1) {
        std::fputs("usage: intel_check [--software]\n", stderr);
        return 2;
    }
    const char* mode = audit::software ? "software-only" : "intel";
    std::printf("target=%s\n", mode);
    const int status = run();
    std::printf("%s target=%s maps=%u\n",
                status == 77 ? "SKIP no matching device" : status ? "FAIL" : "PASS", mode, checks);
    return status;
}
