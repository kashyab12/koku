#include "../../graphics/vulkan/diff.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string_view>
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#undef VK_NO_PROTOTYPES

#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL line %d %s\n", __LINE__, #x); std::exit(1); } } while (0)

namespace audit {
bool seen, selected;
unsigned matches, allocations;
VkDeviceSize total;

bool intel(const VkPhysicalDeviceProperties& p) {
    return p.vendorID == 0x8086 &&
        (p.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
         p.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU);
}

int outcome(bool enumerated, unsigned eligible, bool chosen, bool stream) {
    if (!enumerated) return 1;
    if (!eligible) return !chosen && !stream ? 77 : 1;
    return chosen && stream ? 0 : 1;
}

void inventory(const std::vector<VkPhysicalDevice>& devices, PFN_vkGetPhysicalDeviceProperties get) {
    CHECK(!seen);
    seen = true;
    for (auto gpu : devices) {
        VkPhysicalDeviceProperties p{};
        get(gpu, &p);
        matches += intel(p);
    }
}

void select_gpu(VkPhysicalDevice gpu, PFN_vkGetPhysicalDeviceProperties get) {
    VkPhysicalDeviceProperties p{};
    get(gpu, &p);
    CHECK(!selected && intel(p));
    selected = true;
    std::printf("vendor=8086 device=%04x model=%s type=%d driver=%u\n",
                p.deviceID, p.deviceName, int(p.deviceType), p.driverVersion);
}

constexpr unsigned mapped = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
bool suitable(unsigned flags, unsigned slot) {
    const unsigned required = mapped | (slot < 2 ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT :
                                                   VK_MEMORY_PROPERTY_HOST_CACHED_BIT);
    return slot < 3 && (flags & required) == required;
}

void properties(const VkPhysicalDeviceMemoryProperties& m) {
    for (unsigned i = 0; i < m.memoryHeapCount; ++i)
        std::printf("heap=%u bytes=%llu flags=%x\n", i, (unsigned long long)m.memoryHeaps[i].size,
                    m.memoryHeaps[i].flags);
    for (unsigned i = 0; i < m.memoryTypeCount; ++i) {
        auto t = m.memoryTypes[i];
        std::printf("type=%u heap=%u flags=%x local_mapped_coherent=%d cached_mapped_coherent=%d\n",
                    i, t.heapIndex, t.propertyFlags, suitable(t.propertyFlags, 0), suitable(t.propertyFlags, 2));
    }
}

void allocated(const VkPhysicalDeviceMemoryProperties& m, unsigned i, VkDeviceSize bytes) {
    CHECK(i < m.memoryTypeCount && bytes);
    auto t = m.memoryTypes[i];
    CHECK(t.heapIndex < m.memoryHeapCount && bytes <= m.memoryHeaps[t.heapIndex].size);
    CHECK(suitable(t.propertyFlags, allocations));
    std::printf("slot=%u type=%u heap=%u bytes=%llu\n", allocations, i, t.heapIndex, (unsigned long long)bytes);
    ++allocations;
    total += bytes;
}
}

#ifndef OFFLINE
#include "observed.inc"
#endif

using namespace md::graphics;
using Bytes = std::vector<std::uint8_t>;
using Words = std::vector<std::uint32_t>;

struct Samples {
    std::vector<double> times;
    template<class F> void run(bool record, F fn) {
        using Clock = std::chrono::steady_clock;
        auto start = Clock::now();
        bool ok = fn();
        auto stop = Clock::now();
        CHECK(ok);
        if (record) times.push_back(std::chrono::duration<double, std::micro>(stop-start).count());
    }
    void report(const char* path) {
        CHECK(times.size() == 40);
        std::sort(times.begin(), times.end());
        std::printf(" %s_us_p50=%.3f %s_us_p95=%.3f", path, times[19], path, times[37]);
    }
};

template<class Pair> void exercise(Size s, Pair& pair, bool hardware) {
    const auto stride = s.width * 4;
    Bytes a(stride * s.height, 0x52), b = a;
    Words guard(s.tiles()+1, 42), cpu = guard, gpu = guard;
    CHECK(!pair.resident(gpu) && gpu == guard);
    for (std::string_view pattern : {"same", "edges", "dense"}) {
        b = a;
        if (pattern == "edges") { b[3] ^= 1; b.back() ^= 128; }
        if (pattern == "dense") for (auto& x : b) x ^= 1;
        Words want(s.tiles()+1, pattern == "dense" ? 1 : 0);
        if (pattern == "edges") want.front() = want[s.tiles()-1] = 1;
        want.back() = 42;
        CHECK(pair.upload(a,b));
        gpu = guard;
        CHECK(!pair.resident(Map(gpu).first(s.tiles()-1)) && gpu == guard);
        Samples host, resident, inclusive;
        for (unsigned i=0; i<44; ++i) {
            auto measure = [&](unsigned path) {
                auto& out = path ? gpu : cpu;
                out = guard;
                if (!path) host.run(i>=4, [&]{return compare(s,{a,stride},{b,stride},out)==Result::cpu;});
                else if (path==1) resident.run(i>=4, [&]{return pair.resident(out);});
                else inclusive.run(i>=4, [&]{return pair.upload(a,b) && pair.resident(out);});
                CHECK(out == want);
            };
            if (i%2) { measure(2); measure(1); measure(0); }
            else { measure(0); measure(1); measure(2); }
        }
        if (hardware) {
            std::printf("%ux%u %s n=40", s.width, s.height, pattern.data());
            host.report("cpu"); resident.report("resident"); inclusive.report("upload_resident");
            std::puts("");
        }
    }
}

#ifdef OFFLINE
// A CPU double exercises orchestration and guards only. Never emit GPU timings.
struct Double {
    Size size;
    Bytes a, b;
    bool upload(const Bytes& x, const Bytes& y) { a=x; b=y; return true; }
    bool resident(Map out) {
        auto stride = size.width*4;
        return compare(size,{a,stride},{b,stride},out)==Result::cpu;
    }
};

int main() {
    using namespace audit;
    VkPhysicalDeviceProperties p{};
    p.vendorID = 0x8086;
    for (auto type : {VK_PHYSICAL_DEVICE_TYPE_CPU, VK_PHYSICAL_DEVICE_TYPE_OTHER,
                      VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU}) {
        p.deviceType = type;
        CHECK(!intel(p));
    }
    for (auto type : {VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU, VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU}) {
        p.deviceType = type;
        CHECK(intel(p));
    }
    p.vendorID = 0x10de;
    CHECK(!intel(p));
    CHECK(outcome(true,0,false,false)==77);
    CHECK(outcome(false,0,false,false)==1);
    CHECK(outcome(true,0,true,true)==1);
    CHECK(outcome(true,1,false,false)==1);
    CHECK(outcome(true,1,true,false)==1);
    CHECK(outcome(true,2,true,true)==0);
    constexpr auto local = mapped | VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
    constexpr auto cached = mapped | VK_MEMORY_PROPERTY_HOST_CACHED_BIT;
    CHECK(suitable(local,0) && suitable(local,1) && suitable(cached,2));
    CHECK(!suitable(local,2) && !suitable(cached,0) && !suitable(local|cached,3));
    CHECK(!suitable(local & ~VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,0));
    CHECK(!suitable(cached & ~VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT,2));
    for (auto size : {Size{1,1}, Size{257,129}, Size{1920,1080}}) {
        Double pair{size,{},{}};
        exercise(size,pair,false);
    }
    std::puts("PASS offline policy and 1188 generated maps with CPU double only");
}
#else
int main() {
    using namespace audit;
    for (auto size : {Size{257,129}, Size{1920,1080}}) {
        seen = selected = false;
        matches = allocations = 0;
        total = 0;
        auto stream = make_vulkan_stream(size,VulkanTarget::intel);
        auto status = outcome(seen,matches,selected,bool(stream));
        if (status==77 && size.width==257) {
            std::puts("SKIP no Intel integrated or discrete Vulkan GPU enumerated");
            return 77;
        }
        if (status) {
            std::fprintf(stderr,"FAIL enumeration=%d matches=%u selected=%d stream=%d\n",
                         seen,matches,selected,bool(stream));
            return 1;
        }
        CHECK(allocations==3 && total==stream->buffer_bytes());
        exercise(size,*stream,true);
    }
    std::puts("PASS Intel Vulkan");
}
#endif
