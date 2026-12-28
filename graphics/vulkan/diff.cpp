#include "sessions.hpp"

#include <algorithm>
#include <array>
#include <cstring>
#include <mutex>
#include <utility>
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
// the instance so each device owns its entire dispatch table.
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

struct Device {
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
    VkPipelineLayout layout{};
    VkPipeline pipeline{};
    unsigned family{}, maxAllocations{};
    std::mutex submission;

    // A failed create can leave its output undefined. Publish only owned handles.
    template<class Create, class Info, class Handle>
    bool create_resource(Create create, const Info& info, Handle& owned) {
        Handle handle{};
        if (create(device, &info, nullptr, &handle) != VK_SUCCESS) return false;
        owned = handle;
        return true;
    }

    bool prepare() {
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
        return status == VK_SUCCESS;
    }

    template<class Accept>
    bool initialize(Size extent, VulkanTarget target, Accept accept) {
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
        VkInstance candidateInstance{};
        if (!create || create(&info, nullptr, &candidateInstance) != VK_SUCCESS) return false;
        instance = candidateInstance;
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
                    family = i;
                    maxAllocations = props.limits.maxMemoryAllocationCount;
                    if (prepare() && accept()) return true;
                    reset_device();
                    break;
                }
            }
        }
        return false;
    }

    void reset_device() {
        DestroyPipeline(device, pipeline, nullptr);
        DestroyPipelineLayout(device, layout, nullptr);
        DestroyDescriptorSetLayout(device, bindings, nullptr);
        DestroyDevice(device, nullptr);
        device = {};
        pipeline = {};
        layout = {};
        bindings = {};
    }

    ~Device() {
        if (device) reset_device();
        if (instance && DestroyInstance) DestroyInstance(instance, nullptr);
#ifdef _WIN32
        if (library) FreeLibrary(library);
#else
        if (library) dlclose(library);
#endif
    }
};

class Vulkan final : public VulkanStream {
    const std::shared_ptr<Device> gpu;
    const std::size_t remaining;
    const unsigned slots;
    VkDescriptorPool descriptors{};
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
        if (b.mapped) gpu->UnmapMemory(gpu->device, b.memory);
        gpu->DestroyBuffer(gpu->device, b.handle, nullptr);
        gpu->FreeMemory(gpu->device, b.memory, nullptr);
        b = {};
    }

    bool allocate(Buffer& buffer, VkDeviceSize length, VkBufferUsageFlags usage,
                  VkMemoryPropertyFlags required, VkMemoryPropertyFlags preferred = 0) {
        VkBufferCreateInfo info{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        info.size = length;
        info.usage = usage;
        if (!gpu->create_resource(gpu->CreateBuffer, info, buffer.handle)) return false;
        VkMemoryRequirements req;
        gpu->GetBufferMemoryRequirements(gpu->device, buffer.handle, &req);
        if (req.size > remaining - bytes || count >= slots) {
            limited = true;
            return false;
        }
        for (unsigned pass = 0; pass < (preferred ? 2u : 1u); ++pass) {
            for (unsigned i = 0; i < gpu->memory.memoryTypeCount; ++i) {
                auto flags = gpu->memory.memoryTypes[i].propertyFlags;
                const bool preferredType = (flags & preferred) == preferred;
                if (!(req.memoryTypeBits & (1u << i)) || (flags & required) != required ||
                    preferredType != (pass == 0)) continue;
                VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
                alloc.allocationSize = req.size;
                alloc.memoryTypeIndex = i;
                VkDeviceMemory storage{};
                if (gpu->AllocateMemory(gpu->device, &alloc, nullptr, &storage) != VK_SUCCESS) continue;
                void* mapped = nullptr;
                if ((required & VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT) &&
                    gpu->MapMemory(gpu->device, storage, 0, VK_WHOLE_SIZE, 0, &mapped) != VK_SUCCESS) {
                    gpu->FreeMemory(gpu->device, storage, nullptr);
                    continue;
                }
                buffer.memory = storage;
                buffer.mapped = mapped;
                buffer.coherent = flags & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
                ++count;
                bytes += req.size;
                return gpu->BindBufferMemory(gpu->device, buffer.handle, storage, 0) == VK_SUCCESS;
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
        if (limited || buffers[i].memory) return false;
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
        return (read ? gpu->InvalidateMappedMemoryRanges(gpu->device, 1, &range)
                     : gpu->FlushMappedMemoryRanges(gpu->device, 1, &range)) == VK_SUCCESS;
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
        if (!gpu->create_resource(gpu->CreateCommandPool, pool, commands)) return false;
        VkDescriptorPoolSize capacity{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 3};
        VkDescriptorPoolCreateInfo storage{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        storage.maxSets = storage.poolSizeCount = 1;
        storage.pPoolSizes = &capacity;
        if (!gpu->create_resource(gpu->CreateDescriptorPool, storage, descriptors))
            return false;
        VkDescriptorSet set;
        VkDescriptorSetAllocateInfo sets{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sets.descriptorPool = descriptors;
        sets.descriptorSetCount = 1;
        sets.pSetLayouts = &gpu->bindings;
        if (gpu->AllocateDescriptorSets(gpu->device, &sets, &set) != VK_SUCCESS) return false;
        for (unsigned i = 0; i < buffers.size(); ++i) {
            VkDescriptorBufferInfo view{buffers[i].handle, 0, VK_WHOLE_SIZE};
            VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstSet = set;
            write.dstBinding = i;
            write.descriptorCount = 1;
            write.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            write.pBufferInfo = &view;
            gpu->UpdateDescriptorSets(gpu->device, 1, &write, 0, nullptr);
        }

        for (unsigned mask = 0; mask < recorded.size(); ++mask) {
            if ((mask & staged) == mask && !encode(set, mask)) return false;
        }
        VkFenceCreateInfo syncInfo{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        return gpu->create_resource(gpu->CreateFence, syncInfo, fence);
    }

    bool encode(VkDescriptorSet set, unsigned mask) {
        VkCommandBufferAllocateInfo alloc{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        alloc.commandPool = commands;
        alloc.commandBufferCount = 1;
        auto& command = recorded[mask];
        if (gpu->AllocateCommandBuffers(gpu->device, &alloc, &command) != VK_SUCCESS) return false;
        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        if (gpu->BeginCommandBuffer(command, &begin) != VK_SUCCESS) return false;
        if (mask) {
            VkBufferCopy copy{0, 0, extent.width * extent.height * 4};
            for (unsigned i = 0; i < staging.size(); ++i) {
                if (mask & (1u << i))
                    gpu->CmdCopyBuffer(command, staging[i].handle, buffers[i].handle, 1, &copy);
            }
            VkMemoryBarrier visible{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            visible.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            visible.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
            gpu->CmdPipelineBarrier(command, VK_PIPELINE_STAGE_TRANSFER_BIT,
                                    VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1, &visible,
                                    0, nullptr, 0, nullptr);
        }
        gpu->CmdBindPipeline(command, VK_PIPELINE_BIND_POINT_COMPUTE, gpu->pipeline);
        gpu->CmdBindDescriptorSets(command, VK_PIPELINE_BIND_POINT_COMPUTE, gpu->layout, 0, 1,
                                   &set, 0, nullptr);
        gpu->CmdPushConstants(command, gpu->layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(Size), &extent);
        gpu->CmdDispatch(command, (extent.width + 31) / 32, (extent.height + 31) / 32, 1);
        VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        barrier.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
        barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        gpu->CmdPipelineBarrier(command, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                                VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &barrier, 0, nullptr, 0, nullptr);
        return gpu->EndCommandBuffer(command) == VK_SUCCESS;
    }

    bool dispatch(Map out) noexcept {
        VkSubmitInfo work{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        work.commandBufferCount = 1;
        work.pCommandBuffers = &recorded[pending];
        if (gpu->ResetFences(gpu->device, 1, &fence) != VK_SUCCESS) return false;
        {
            std::lock_guard lock(gpu->submission);
            if (gpu->QueueSubmit(gpu->queue, 1, &work, fence) != VK_SUCCESS) return false;
        }
        if (gpu->WaitForFences(gpu->device, 1, &fence, VK_TRUE, UINT64_MAX) != VK_SUCCESS) {
            std::lock_guard lock(gpu->submission);
            gpu->DeviceWaitIdle(gpu->device);
            return false;
        }
        pending = 0;
        if (!sync(buffers[2], true)) return false;
        std::memcpy(out.data(), buffers[2].mapped, out.size_bytes());
        return true;
    }

public:
    Vulkan(Size size, std::shared_ptr<Device> shared, std::size_t capacity = SIZE_MAX,
           unsigned available = UINT32_MAX)
        : VulkanStream(size), gpu(std::move(shared)), remaining(capacity), slots(available) {}

    unsigned count = 0;
    bool limited = false;
    bool initialize() {
        return input(0) && input(1) &&
               allocate(buffers[2], extent.tiles() * 4, VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,
                        VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT, VK_MEMORY_PROPERTY_HOST_CACHED_BIT) &&
               record(gpu->family);
    }

    ~Vulkan() override {
        gpu->DestroyFence(gpu->device, fence, nullptr);
        gpu->DestroyCommandPool(gpu->device, commands, nullptr);
        gpu->DestroyDescriptorPool(gpu->device, descriptors, nullptr);
        for (auto& b : buffers) release(b);
        for (auto& b : staging) release(b);
    }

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
        auto gpu = std::make_shared<Device>();
        std::unique_ptr<Vulkan> stream;
        if (gpu->initialize(size, target, [&] {
                auto candidate = std::make_unique<Vulkan>(size, gpu);
                if (!candidate->initialize()) return false;
                stream = std::move(candidate);
                return true;
            })) return stream;
    } catch (const std::bad_alloc&) {}
    return {};
}

struct VulkanBudget::State {
    State(Usage cap, VulkanTarget kind) : limits(cap), target(kind) {}
    const Usage limits;
    const VulkanTarget target;
    std::mutex admission;
    Usage used;
    unsigned allocations = 0;
    std::shared_ptr<Device> gpu;
    bool unavailable = false;
};

VulkanBudget::VulkanBudget(Usage limits, VulkanTarget target)
    : state_(std::make_shared<State>(limits, target)) {}

VulkanBudget::Usage VulkanBudget::usage() const {
    std::lock_guard lock(state_->admission);
    return state_->used;
}

VulkanSession::~VulkanSession() { release(); }

void VulkanSession::release() noexcept {
    if (!stream_) return;
    std::lock_guard lock(state_->admission);
    const auto bytes = stream_->buffer_bytes();
    stream_.reset();
    state_->used.bytes -= bytes;
    --state_->used.workspaces;
    state_->allocations -= allocations_;
    seeded_ = false;
}

void VulkanSession::cancel() noexcept {
    cancelled_ = true;
    release();
}

bool VulkanSession::prepare(Size size) {
    if (retired_ || cancelled_) return false;
    if (stream_ && size.width == size_.width && size.height == size_.height) return true;
    release();
    if (!size.tiles()) return false;

    auto& host = *state_;
    std::lock_guard lock(host.admission);
    const auto remaining = host.limits.bytes - host.used.bytes;
    const auto payload = size.width * size.height * 8 + size.tiles() * 4;
    if (host.unavailable || host.used.workspaces >= host.limits.workspaces ||
        payload > remaining) return false;

    try {
        if (!host.gpu) {
            auto device = std::make_shared<Device>();
            if (!device->initialize(size, host.target, [] { return true; })) {
                host.unavailable = true;
                return false;
            }
            host.gpu = std::move(device);
        }
        auto workspace = std::make_unique<Vulkan>(size, host.gpu, remaining,
                                                  host.gpu->maxAllocations - host.allocations);
        if (!workspace->initialize()) {
            // Pressure can clear when a sibling leaves. Driver failures retire this stream.
            retired_ = !workspace->limited;
            return false;
        }
        host.used.bytes += workspace->buffer_bytes();
        ++host.used.workspaces;
        allocations_ = workspace->count;
        host.allocations += allocations_;
        size_ = size;
        stream_ = std::move(workspace);
        return true;
    } catch (const std::bad_alloc&) {
        retired_ = true;
        return false;
    }
}

Result VulkanSession::compare(Size size, Pixels a, Pixels b, Map out, std::stop_token stop) {
    return run(false, size, a, b, out, stop);
}

Result VulkanSession::advance(Size size, Pixels a, Pixels b, Map out, std::stop_token stop) {
    return run(true, size, a, b, out, stop);
}

Result VulkanSession::run(bool sequential, Size size, Pixels a, Pixels b, Map out,
                          std::stop_token stop) {
    if (stop.stop_requested()) cancel();
    if (cancelled_) return Result::invalid;
    const auto tiles = size.tiles();
    if (!tiles || out.size() < tiles || a.size() != size.width * size.height * 4 ||
        b.size() != a.size()) {
        release();
        return Result::invalid;
    }
    scratch_.resize(tiles);
    const bool admitted = prepare(size);
    if (stop.stop_requested()) {
        cancel();
        return Result::invalid;
    }
    Result result = Result::cpu;
    if (admitted) {
        seeded_ = sequential && seeded_ ? stream_->advance(b, scratch_)
                                        : stream_->upload(a, b) && stream_->resident(scratch_);
        if (seeded_) {
            result = Result::accelerated;
        } else {
            retired_ = true;
            release();
            result = Result::fallback;
        }
    }
    if (!seeded_) {
        const auto row = size.width * 4;
        graphics::compare(size, {a, row}, {b, row}, scratch_);
    }
    if (stop.stop_requested()) {
        cancel();
        return Result::invalid;
    }
    std::copy(scratch_.begin(), scratch_.end(), out.begin());
    return result;
}

} // namespace md::graphics
