// Linux test only. Interpose the SDK's loader lookup, never the driver's calls.
#include "vulkan/sessions.hpp"
#include <vulkan/vulkan_core.h>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <thread>

using namespace md::graphics;
namespace {
PFN_vkGetInstanceProcAddr lookup;
PFN_vkCreateFence create;
PFN_vkWaitForFences wait;
PFN_vkGetBufferMemoryRequirements requirements;
PFN_vkAllocateMemory allocate;
PFN_vkFreeMemory release;
unsigned loads, live, peak;
bool failFence, failWait, pad, missing, stage;
std::stop_source* interrupt;

VkResult fence(VkDevice d, const VkFenceCreateInfo* info, const VkAllocationCallbacks* cb,
               VkFence* out) {
    if (failFence) return VK_ERROR_OUT_OF_HOST_MEMORY;
    return create(d, info, cb, out);
}

VkResult finish(VkDevice d, unsigned n, const VkFence* f, VkBool32 all, uint64_t timeout) {
    if (interrupt) std::jthread([] { interrupt->request_stop(); }).join();
    if (failWait) return VK_ERROR_OUT_OF_HOST_MEMORY;
    return wait(d, n, f, all, timeout);
}

void padded(VkDevice d, VkBuffer b, VkMemoryRequirements* req) {
    requirements(d, b, req);
    if (pad) req->size += 4096;
}

VkResult track(VkDevice d, const VkMemoryAllocateInfo* info, const VkAllocationCallbacks* cb,
               VkDeviceMemory* memory) {
    // Deny the first direct allocation on the single-type software driver.
    if (stage) {
        stage = false;
        return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    }
    auto status = allocate(d, info, cb, memory);
    if (status == VK_SUCCESS) peak = std::max(peak, ++live);
    return status;
}

void drop(VkDevice d, VkDeviceMemory memory, const VkAllocationCallbacks* cb) {
    if (memory) --live;
    release(d, memory, cb);
}

PFN_vkVoidFunction resolve(VkInstance instance, const char* name) {
    auto proc = lookup(instance, name);
#define HOOK(api, original, replacement) \
    if (!std::strcmp(name, #api)) { \
        original = reinterpret_cast<PFN_##api>(proc); \
        return reinterpret_cast<PFN_vkVoidFunction>(replacement); \
    }
    HOOK(vkCreateFence, create, fence)
    HOOK(vkWaitForFences, wait, finish)
    HOOK(vkGetBufferMemoryRequirements, requirements, padded)
    HOOK(vkAllocateMemory, allocate, track)
    HOOK(vkFreeMemory, release, drop)
#undef HOOK
    return proc;
}
} // namespace

extern "C" void* __real_dlsym(void*, const char*);
extern "C" void* __wrap_dlsym(void* library, const char* name) {
    auto proc = __real_dlsym(library, name);
    if (std::strcmp(name, "vkGetInstanceProcAddr")) return proc;
    ++loads;
    if (missing) return nullptr;
    lookup = reinterpret_cast<PFN_vkGetInstanceProcAddr>(proc);
    return reinterpret_cast<void*>(resolve);
}

int main() {
    constexpr Size size{33, 65};
    constexpr auto software = VulkanTarget::software;
    std::vector<uint8_t> a(33 * 65 * 4), b = a;
    b.back() = 1;
    std::vector<uint32_t> map(6, 7);
    assert(!live);
    auto initial = loads;
    VulkanBudget off({0, 1 << 20}, software);
    VulkanSession disabled(off);
    assert(!disabled.prepare(size) && loads == initial);
    missing = true;
    VulkanBudget absent({1, 1 << 20}, software);
    VulkanSession cpu(absent);
    assert(cpu.compare(size, a, b, map) == Result::cpu && map.back());
    assert(!cpu.prepare(size) && loads == initial + 1);
    missing = false;
    map.assign(6, 7);
    VulkanBudget small({1, 2 * a.size() + 6 * 4 + 4096}, software);
    VulkanSession tight(small);
    peak = 0;
    pad = true;
    assert(!tight.prepare(size) && !small.usage().bytes && !live && peak == 1);
    pad = false;
    assert(tight.prepare(size));
    tight.cancel();

    initial = loads;
    VulkanBudget host({2, 1 << 20}, software);
    VulkanSession good(host), failed(host), stopped(host);
    assert(loads == initial && good.prepare(size));
    const auto held = live;
    assert(held && loads == initial + 1);
    failFence = true;
    assert(!failed.prepare(size) && live == held && host.usage().workspaces == 1);
    failFence = false;
    assert(!failed.prepare(size));
    std::stop_source stop;
    interrupt = &stop;
    assert(stopped.compare(size, a, b, map, stop.get_token()) == Result::invalid);
    interrupt = nullptr;
    assert(map == std::vector<uint32_t>(6, 7) && !stopped.prepare(size) && live == held);
    assert(good.compare(size, a, b, map) == Result::accelerated && map.back());
    failWait = true;
    assert(good.advance(size, b, b, map) == Result::fallback && !map.back());
    failWait = false;
    assert(good.compare(size, a, b, map) == Result::cpu && map.back());
    assert(!live && !host.usage().bytes && loads == initial + 1);
    VulkanSession mixed(host);
    stage = true;
    assert(mixed.compare(size, a, b, map) == Result::accelerated && map.back());
    assert(live == 4 && host.usage().bytes >= 3 * a.size() + map.size() * 4);
    assert(mixed.advance(size, b, b, map) == Result::accelerated && !map.back());
    assert(mixed.advance(size, b, a, map) == Result::accelerated && map.back());
    assert(mixed.compare(size, {}, b, map) == Result::invalid && map.back() && !live);
    assert(!make_vulkan(size));
    auto legacy = make_vulkan_stream(size, software);
    assert(legacy && legacy->compare(a, b, map) == Result::accelerated && map.back());
    legacy.reset();
    assert(!live);
    std::puts("lazy setup, unavailable loader, padding, staged input, partial allocation, stop after submit, wait failure, retirement, legacy passed");
}
