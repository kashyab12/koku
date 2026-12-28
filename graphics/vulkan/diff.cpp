#include "diff.hpp"

#include <array>
#include <cstring>
#include <vector>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <dlfcn.h>
#endif
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include "tiles_spv.h"

namespace md::graphics {
namespace {
static_assert(tile == 32 && sizeof(Size) == 8);

// Keep even loader availability optional. Bind the Vulkan 1.0 core through
// the instance so each workspace owns its entire dispatch table.
#define INSTANCE_API(F) \
    F(DestroyInstance) F(EnumeratePhysicalDevices) F(GetPhysicalDeviceProperties) \
    F(GetPhysicalDeviceQueueFamilyProperties) F(GetPhysicalDeviceMemoryProperties) \
    F(CreateDevice) F(DestroyDevice) F(GetDeviceQueue) F(DeviceWaitIdle) \
    F(CreateBuffer) F(GetBufferMemoryRequirements) F(AllocateMemory) \
    F(BindBufferMemory) F(MapMemory) F(UnmapMemory) F(DestroyBuffer) F(FreeMemory) \
    F(CreateDescriptorSetLayout) F(DestroyDescriptorSetLayout) \
    F(CreateDescriptorPool) F(DestroyDescriptorPool) F(AllocateDescriptorSets) \
    F(UpdateDescriptorSets) F(CreatePipelineLayout) F(DestroyPipelineLayout) \
    F(CreateShaderModule) F(DestroyShaderModule) F(CreateComputePipelines) \
    F(DestroyPipeline) F(CreateCommandPool) F(DestroyCommandPool) \
    F(AllocateCommandBuffers) F(BeginCommandBuffer) F(CmdBindPipeline) \
    F(CmdBindDescriptorSets) F(CmdPushConstants) F(CmdDispatch) \
    F(CmdCopyBuffer) F(FlushMappedMemoryRanges) F(InvalidateMappedMemoryRanges) \
    F(CmdPipelineBarrier) F(EndCommandBuffer) F(CreateFence) F(DestroyFence) \
    F(ResetFences) F(QueueSubmit) F(WaitForFences)

struct Buffer {
    VkBuffer handle{};
    VkDeviceMemory memory{};
    void* mapped{};
    bool coherent{};
};

class Vulkan final : public VulkanStream {
#ifdef _WIN32
    HMODULE library = LoadLibraryExW(L"vulkan-1.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
#else
    void* library = dlopen("libvulkan.so.1", RTLD_NOW | RTLD_LOCAL);
#endif
#define DECLARE(name) PFN_vk##name name{};
    INSTANCE_API(DECLARE)
#undef DECLARE
    VkInstance instance{};
    VkDevice device{};
    VkQueue queue{};
    VkPhysicalDeviceMemoryProperties memory{};
    VkDescriptorSetLayout bindings{};
    VkDescriptorPool descriptors{};
    VkPipelineLayout layout{};
    VkPipeline pipeline{};
    VkCommandPool commands{};
    // Each bit selects a staged input to copy before the same shader dispatch.
    std::array<VkCommandBuffer, 4> recorded{};
    std::array<Buffer, 2> staging{};
    unsigned staged = 0, pending = 0;
    VkFence fence{};
    std::array<Buffer, 3> buffers{};
    std::size_t bytes = 0;
    unsigned oldest = 0;
    bool ready = false, retired = false;

    void release(Buffer& b) {
        if (b.mapped) UnmapMemory(device, b.memory);
        DestroyBuffer(device, b.handle, nullptr);
        FreeMemory(device, b.memory, nullptr);
        b = {};
    }

    // A failed create can leave its output undefined. Publish only owned handles.
    template<class Create, class Info, class Handle>
    bool create_resource(Create create, const Info& info, Handle& owned) {
        Handle handle{};
        if (create(device, &info, nullptr, &handle) != VK_SUCCESS) return false;
        owned = handle;
        return true;
    }

    bool allocate(Buffer& buffer, VkDeviceSize length, VkBufferUsageFlags usage,
                  VkMemoryPropertyFlags required, VkMemoryPropertyFlags preferred = 0) {
        VkBufferCreateInfo info{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        info.size = length;
        info.usage = usage;
        if (!create_resource(CreateBuffer, info, buffer.handle)) return false;
        VkMemoryRequirements req;
        GetBufferMemoryRequirements(device, buffer.handle, &req);
        for (unsigned pass = 0; pass < (preferred ? 2u : 1u); ++pass) {
            for (unsigned i = 0; i < memory.memoryTypeCount; ++i) {
                auto flags = memory.memoryTypes[i].propertyFlags;
                const bool preferredType = (flags & preferred) == preferred;
                if (!(req.memoryTypeBits & (1u << i)) || (flags & required) != required ||
                    preferredType != (pass == 0)) continue;
                VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
                alloc.allocationSize = req.size;
                alloc.memoryTypeIndex = i;
                VkDeviceMemory storage{};
                if (AllocateMemory(device, &alloc, nullptr, &storage) != VK_SUCCESS) continue;
                void* mapped = nullptr;
                if ((required & VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT) &&
                    MapMemory(device, storage, 0, VK_WHOLE_SIZE, 0, &mapped) != VK_SUCCESS) {
                    FreeMemory(device, storage, nullptr);
                    continue;
                }
                buffer.memory = storage;
                buffer.mapped = mapped;
                buffer.coherent = flags & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
                bytes += req.size;
                return BindBufferMemory(device, buffer.handle, storage, 0) == VK_SUCCESS;
            }
        }
        return false;
    }

    bool input(unsigned i) {
        const auto length = extent.width * extent.height * 4;
        constexpr auto local = VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
        constexpr auto host = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT;
        constexpr auto coherent = VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        constexpr auto storage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
        if (allocate(buffers[i], length, storage, local | host, coherent)) return true;
        // Discrete GPUs may have no mappable VRAM or only a small aperture.
        if (buffers[i].memory) return false;
        release(buffers[i]);
        staged |= 1u << i;
        return allocate(buffers[i], length, storage | VK_BUFFER_USAGE_TRANSFER_DST_BIT, local) &&
               allocate(staging[i], length, VK_BUFFER_USAGE_TRANSFER_SRC_BIT, host, coherent);
    }

    bool sync(const Buffer& buffer, bool read) {
        if (buffer.coherent) return true;
        // Each mapping covers a dedicated allocation, including the last partial atom.
        VkMappedMemoryRange range{VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE};
        range.memory = buffer.memory;
        range.size = VK_WHOLE_SIZE;
        return (read ? InvalidateMappedMemoryRanges(device, 1, &range)
                     : FlushMappedMemoryRanges(device, 1, &range)) == VK_SUCCESS;
    }

    bool write(unsigned i, std::span<const std::uint8_t> frame) {
        const auto& dst = staging[i].mapped ? staging[i] : buffers[i];
        std::memcpy(dst.mapped, frame.data(), frame.size());
        pending |= staged & (1u << i);
        return sync(dst, false);
    }

    bool record(unsigned family) {
        VkCommandPoolCreateInfo pool{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pool.queueFamilyIndex = family;
        if (!create_resource(CreateCommandPool, pool, commands)) return false;
        VkDescriptorPoolSize capacity{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 3};
        VkDescriptorPoolCreateInfo storage{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        storage.maxSets = storage.poolSizeCount = 1;
        storage.pPoolSizes = &capacity;
        if (!create_resource(CreateDescriptorPool, storage, descriptors))
            return false;
        VkDescriptorSet set;
        VkDescriptorSetAllocateInfo sets{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sets.descriptorPool = descriptors;
        sets.descriptorSetCount = 1;
        sets.pSetLayouts = &bindings;
        if (AllocateDescriptorSets(device, &sets, &set) != VK_SUCCESS) return false;
        for (unsigned i = 0; i < buffers.size(); ++i) {
            VkDescriptorBufferInfo view{buffers[i].handle, 0, VK_WHOLE_SIZE};
            VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstSet = set;
            write.dstBinding = i;
            write.descriptorCount = 1;
            write.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            write.pBufferInfo = &view;
            UpdateDescriptorSets(device, 1, &write, 0, nullptr);
        }

        for (unsigned mask = 0; mask < recorded.size(); ++mask) {
            if ((mask & staged) == mask && !encode(set, mask)) return false;
        }
        VkFenceCreateInfo syncInfo{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        return create_resource(CreateFence, syncInfo, fence);
    }

    bool encode(VkDescriptorSet set, unsigned mask) {
        VkCommandBufferAllocateInfo alloc{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        alloc.commandPool = commands;
        alloc.commandBufferCount = 1;
        auto& command = recorded[mask];
        if (AllocateCommandBuffers(device, &alloc, &command) != VK_SUCCESS) return false;
        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        if (BeginCommandBuffer(command, &begin) != VK_SUCCESS) return false;
        if (mask) {
            VkBufferCopy copy{0, 0, extent.width * extent.height * 4};
            for (unsigned i = 0; i < staging.size(); ++i) {
                if (mask & (1u << i))
                    CmdCopyBuffer(command, staging[i].handle, buffers[i].handle, 1, &copy);
            }
            VkMemoryBarrier visible{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            visible.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            visible.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
            CmdPipelineBarrier(command, VK_PIPELINE_STAGE_TRANSFER_BIT,
                               VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1, &visible,
                               0, nullptr, 0, nullptr);
        }
        CmdBindPipeline(command, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
        CmdBindDescriptorSets(command, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 1,
                              &set, 0, nullptr);
        CmdPushConstants(command, layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(Size), &extent);
        CmdDispatch(command, (extent.width + 31) / 32, (extent.height + 31) / 32, 1);
        VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        barrier.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
        barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        CmdPipelineBarrier(command, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                           VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &barrier, 0, nullptr, 0, nullptr);
        return EndCommandBuffer(command) == VK_SUCCESS;
    }

    bool prepare(unsigned family) {
        VkDescriptorSetLayoutBinding slots[3]{};
        for (unsigned i = 0; i < 3; ++i)
            slots[i] = {i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
        VkDescriptorSetLayoutCreateInfo spec{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        spec.bindingCount = 3;
        spec.pBindings = slots;
        if (!create_resource(CreateDescriptorSetLayout, spec, bindings))
            return false;
        VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(Size)};
        VkPipelineLayoutCreateInfo params{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        params.setLayoutCount = params.pushConstantRangeCount = 1;
        params.pSetLayouts = &bindings;
        params.pPushConstantRanges = &range;
        if (!create_resource(CreatePipelineLayout, params, layout)) return false;
        VkShaderModuleCreateInfo code{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        code.codeSize = sizeof(tiles_spv);
        code.pCode = tiles_spv;
        VkComputePipelineCreateInfo compute{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        compute.layout = layout;
        compute.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        compute.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
        compute.stage.pName = "main";
        if (CreateShaderModule(device, &code, nullptr, &compute.stage.module) != VK_SUCCESS)
            return false;
        auto status = CreateComputePipelines(device, VK_NULL_HANDLE, 1, &compute, nullptr, &pipeline);
        DestroyShaderModule(device, compute.stage.module, nullptr);
        return status == VK_SUCCESS && record(family);
    }

    bool dispatch(Map out) noexcept {
        VkSubmitInfo work{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        work.commandBufferCount = 1;
        work.pCommandBuffers = &recorded[pending];
        if (ResetFences(device, 1, &fence) != VK_SUCCESS ||
            QueueSubmit(queue, 1, &work, fence) != VK_SUCCESS) return false;
        if (WaitForFences(device, 1, &fence, VK_TRUE, UINT64_MAX) != VK_SUCCESS) {
            DeviceWaitIdle(device);
            return false;
        }
        pending = 0;
        if (!sync(buffers[2], true)) return false;
        std::memcpy(out.data(), buffers[2].mapped, out.size_bytes());
        return true;
    }

public:
    explicit Vulkan(Size size) : VulkanStream(size) {}

    bool upload(std::span<const std::uint8_t> a, std::span<const std::uint8_t> b) noexcept override {
        ready = false;
        const auto length = extent.width * extent.height * 4;
        if (retired || a.size() != length || b.size() != length) return false;
        if (!write(0, a) || !write(1, b)) {
            retired = true;
            return false;
        }
        oldest = 0;
        ready = true;
        return true;
    }

    bool advance(std::span<const std::uint8_t> next, Map out) noexcept override {
        if (!ready || out.size() < extent.tiles() ||
            next.size() != extent.width * extent.height * 4) return false;
        // The preceding fence has completed. Rewrite only the older slot.
        if (!write(oldest, next)) {
            ready = false;
            retired = true;
            return false;
        }
        oldest ^= 1;
        return resident(out);
    }

    bool resident(Map out) noexcept override {
        if (!ready || out.size() < extent.tiles()) return false;
        if (dispatch(out.first(extent.tiles()))) return true;
        ready = false;
        retired = true;
        return false;
    }

    std::size_t buffer_bytes() const noexcept override { return bytes; }

    bool initialize(VulkanTarget target) {
        if (!library) return false;
#ifdef _WIN32
        auto get = reinterpret_cast<PFN_vkGetInstanceProcAddr>(
            GetProcAddress(library, "vkGetInstanceProcAddr"));
#else
        auto get = reinterpret_cast<PFN_vkGetInstanceProcAddr>(dlsym(library, "vkGetInstanceProcAddr"));
#endif
        if (!get) return false;
        auto create = reinterpret_cast<PFN_vkCreateInstance>(get(nullptr, "vkCreateInstance"));
        VkInstanceCreateInfo info{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        if (!create || create(&info, nullptr, &instance) != VK_SUCCESS) return false;
#define LOAD(name) if (!(name = reinterpret_cast<PFN_vk##name>(get(instance, "vk" #name)))) return false;
        INSTANCE_API(LOAD)
#undef LOAD
#undef INSTANCE_API
        unsigned count = 0;
        if (EnumeratePhysicalDevices(instance, &count, nullptr) != VK_SUCCESS || !count)
            return false;
        std::vector<VkPhysicalDevice> devices(count);
        if (EnumeratePhysicalDevices(instance, &count, devices.data()) != VK_SUCCESS) return false;
        devices.resize(count);
        for (auto kind : {VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU, VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU,
                          VK_PHYSICAL_DEVICE_TYPE_CPU}) {
            if ((kind == VK_PHYSICAL_DEVICE_TYPE_CPU) != (target == VulkanTarget::software))
                continue;
            for (auto gpu : devices) {
                VkPhysicalDeviceProperties props;
                GetPhysicalDeviceProperties(gpu, &props);
                // The grid, 128 lanes and three storage bindings fit Vulkan 1.0
                // minimum limits. Keep the descriptor range check tied to our frame cap.
                if (extent.width * extent.height * 4 > props.limits.maxStorageBufferRange) continue;
                if (props.deviceType != kind ||
                    (target == VulkanTarget::nvidia && props.vendorID != 0x10de) ||
                    (target == VulkanTarget::amd && props.vendorID != 0x1002) ||
                    (target == VulkanTarget::intel && props.vendorID != 0x8086)) continue;
                GetPhysicalDeviceQueueFamilyProperties(gpu, &count, nullptr);
                std::vector<VkQueueFamilyProperties> families(count);
                GetPhysicalDeviceQueueFamilyProperties(gpu, &count, families.data());
                for (unsigned i = 0; i < count; ++i) {
                    if (!(families[i].queueFlags & VK_QUEUE_COMPUTE_BIT)) continue;
                    float priority = 0.5f;
                    VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
                    q.queueFamilyIndex = i;
                    q.queueCount = 1;
                    q.pQueuePriorities = &priority;
                    VkDeviceCreateInfo request{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
                    request.queueCreateInfoCount = 1;
                    request.pQueueCreateInfos = &q;
                    VkDevice candidate{};
                    if (CreateDevice(gpu, &request, nullptr, &candidate) != VK_SUCCESS) break;
                    device = candidate;
                    GetDeviceQueue(device, i, 0, &queue);
                    GetPhysicalDeviceMemoryProperties(gpu, &memory);
                    if (input(0) && input(1) &&
                        allocate(buffers[2], extent.tiles() * 4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,
                                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT, VK_MEMORY_PROPERTY_HOST_CACHED_BIT) &&
                        prepare(i)) return true;
                    reset_device();
                    break;
                }
            }
        }
        return false;
    }

    void reset_device() {
        DestroyFence(device, fence, nullptr);
        DestroyCommandPool(device, commands, nullptr);
        DestroyDescriptorPool(device, descriptors, nullptr);
        DestroyPipeline(device, pipeline, nullptr);
        DestroyPipelineLayout(device, layout, nullptr);
        DestroyDescriptorSetLayout(device, bindings, nullptr);
        for (auto& b : buffers) release(b);
        for (auto& b : staging) release(b);
        DestroyDevice(device, nullptr);
        device = {};
        fence = {};
        commands = {};
        descriptors = {};
        pipeline = {};
        layout = {};
        bindings = {};
        recorded = {};
        bytes = 0;
        staged = 0;
    }

    ~Vulkan() override {
        if (device) reset_device();
        if (instance && DestroyInstance) DestroyInstance(instance, nullptr);
#ifdef _WIN32
        if (library) FreeLibrary(library);
#else
        if (library) dlclose(library);
#endif
    }
};
} // namespace

Result VulkanPair::compare(std::span<const std::uint8_t> a,
                           std::span<const std::uint8_t> b, Map out) noexcept {
    const auto length = extent.width * extent.height * 4;
    if (a.size() != length || b.size() != length || out.size() < extent.tiles())
        return Result::invalid;
    if (upload(a, b) && resident(out)) return Result::accelerated;
    auto row = extent.width * 4;
    return graphics::compare(extent, {a, row}, {b, row}, out) == Result::cpu
               ? Result::fallback : Result::invalid;
}

std::unique_ptr<VulkanPair> make_vulkan(Size size) noexcept {
    return make_vulkan_stream(size, VulkanTarget::hardware);
}

std::unique_ptr<VulkanStream> make_vulkan_stream(Size size, VulkanTarget target) noexcept {
    if (!size.tiles()) return {};
    try {
        auto gpu = std::make_unique<Vulkan>(size);
        if (gpu->initialize(target)) return gpu;
    } catch (const std::bad_alloc&) {}
    return {};
}
} // namespace md::graphics
