#pragma once
#include "ingest.hpp"
#include <vulkan/vulkan.h>
#include <fcntl.h>
#include <cstdio>
#include <cstdlib>
namespace experiment {
class Vulkan {
    VkInstance instance{};
    VkPhysicalDevice physical{};
    VkDevice device{};
    VkQueue queue{};
    uint32_t family{};
    VkCommandPool pool{};
    VkCommandBuffer cmd{};
    VkFence fence{};
    PFN_vkGetMemoryFdPropertiesKHR fd_properties{};
    bool initialized{}, retired{};
    static void success(VkResult v) { require(v == VK_SUCCESS, "Vulkan operation failed"); }
    void init(bool dma) {
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.apiVersion = VK_API_VERSION_1_1;
        VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        ci.pApplicationInfo = &app;
        success(vkCreateInstance(&ci, nullptr, &instance));
        uint32_t n = 0;
        success(vkEnumeratePhysicalDevices(instance, &n, nullptr));
        std::vector<VkPhysicalDevice> devices(n);
        success(vkEnumeratePhysicalDevices(instance, &n, devices.data()));
        const char *exts[] = {VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,
                              VK_EXT_EXTERNAL_MEMORY_DMA_BUF_EXTENSION_NAME,
                              VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME};
        for (auto gpu : devices) {
            VkPhysicalDeviceProperties props;
            vkGetPhysicalDeviceProperties(gpu, &props);
            if (props.apiVersion < VK_API_VERSION_1_1)
                continue;
            if (dma) {
                uint32_t count = 0;
                success(vkEnumerateDeviceExtensionProperties(gpu, nullptr, &count, nullptr));
                std::vector<VkExtensionProperties> supported(count);
                success(vkEnumerateDeviceExtensionProperties(gpu, nullptr, &count, supported.data()));
                unsigned found = 0;
                for (auto name : exts)
                    for (auto &e : supported)
                        if (!strcmp(name, e.extensionName))
                            ++found;
                if (found != 3)
                    continue;
                VkPhysicalDeviceExternalBufferInfo query{
                    VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_BUFFER_INFO};
                query.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
                query.handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
                VkExternalBufferProperties caps{VK_STRUCTURE_TYPE_EXTERNAL_BUFFER_PROPERTIES};
                vkGetPhysicalDeviceExternalBufferProperties(gpu, &query, &caps);
                auto c = caps.externalMemoryProperties;
                if (!(c.externalMemoryFeatures & VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT) ||
                    !(c.compatibleHandleTypes & query.handleType))
                    continue;
            }
            uint32_t count = 0;
            vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, nullptr);
            std::vector<VkQueueFamilyProperties> queues(count);
            vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, queues.data());
            for (family = 0; family < count; family++)
                if (queues[family].queueCount && (queues[family].queueFlags & VK_QUEUE_TRANSFER_BIT))
                    break;
            if (family == count)
                continue;
            physical = gpu;
            printf("Vulkan device type=%u (%s)\n", props.deviceType,
                   props.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU ? "software" : "non-CPU");
            break;
        }
        require(physical, "no compatible Vulkan device");
        float priority = 1;
        VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
        q.queueFamilyIndex = family;
        q.queueCount = 1;
        q.pQueuePriorities = &priority;
        VkDeviceCreateInfo info{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
        info.queueCreateInfoCount = 1;
        info.pQueueCreateInfos = &q;
        if (dma) {
            info.enabledExtensionCount = 3;
            info.ppEnabledExtensionNames = exts;
        }
        success(vkCreateDevice(physical, &info, nullptr, &device));
        vkGetDeviceQueue(device, family, 0, &queue);
        if (dma) {
            fd_properties = reinterpret_cast<PFN_vkGetMemoryFdPropertiesKHR>(
                vkGetDeviceProcAddr(device, "vkGetMemoryFdPropertiesKHR"));
            require(fd_properties, "missing FD properties");
        }
        VkCommandPoolCreateInfo pc{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pc.queueFamilyIndex = family;
        success(vkCreateCommandPool(device, &pc, nullptr, &pool));
        VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        ca.commandPool = pool;
        ca.commandBufferCount = 1;
        success(vkAllocateCommandBuffers(device, &ca, &cmd));
        VkFenceCreateInfo fc{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        success(vkCreateFence(device, &fc, nullptr, &fence));
        initialized = true;
    }
    struct Allocation {
        VkDevice device;
        VkBuffer buffer{};
        VkDeviceMemory memory{};
        ~Allocation() {
            vkDestroyBuffer(device, buffer, nullptr);
            vkFreeMemory(device, memory, nullptr);
        }
    };
    void make(Allocation &a, uint32_t size, VkBufferUsageFlags usage, int fd = -1) {
        VkExternalMemoryBufferCreateInfo external{VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO};
        external.handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
        VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bi.size = size;
        bi.usage = usage;
        if (fd >= 0)
            bi.pNext = &external;
        success(vkCreateBuffer(device, &bi, nullptr, &a.buffer));
        VkMemoryRequirements req;
        vkGetBufferMemoryRequirements(device, a.buffer, &req);
        VkMemoryDedicatedAllocateInfo dedicated{VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO};
        dedicated.buffer = a.buffer;
        VkImportMemoryFdInfoKHR import_fd{VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR, &dedicated};
        import_fd.handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
        VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, &dedicated};
        alloc.allocationSize = req.size;
        VkMemoryPropertyFlags flags =
            VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        if (fd >= 0) {
            require(req.size == size, "DMA size mismatch");
            VkMemoryFdPropertiesKHR props{VK_STRUCTURE_TYPE_MEMORY_FD_PROPERTIES_KHR};
            success(fd_properties(device, import_fd.handleType, fd, &props));
            req.memoryTypeBits &= props.memoryTypeBits;
            flags = 0;
            alloc.pNext = &import_fd;
        }
        VkPhysicalDeviceMemoryProperties mem;
        vkGetPhysicalDeviceMemoryProperties(physical, &mem);
        uint32_t i = 0;
        for (; i < mem.memoryTypeCount; i++)
            if ((req.memoryTypeBits & (1u << i)) && (mem.memoryTypes[i].propertyFlags & flags) == flags)
                break;
        require(i < mem.memoryTypeCount, "incompatible memory type");
        alloc.memoryTypeIndex = i;
        // Vulkan takes the duplicate only on successful allocation. PipeWire keeps its fd.
        if (fd >= 0) {
            import_fd.fd = fcntl(fd, F_DUPFD_CLOEXEC, 0);
            require(import_fd.fd >= 0, "dup");
        }
        auto result = vkAllocateMemory(device, &alloc, nullptr, &a.memory);
        if (result != VK_SUCCESS && fd >= 0)
            close(import_fd.fd);
        success(result);
        success(vkBindBufferMemory(device, a.buffer, a.memory, 0));
    }

  public:
    Vulkan() = default;
    Vulkan(const Vulkan &) = delete;
    Vulkan &operator=(const Vulkan &) = delete;
    ~Vulkan() {
        if (device) {
            vkDestroyFence(device, fence, nullptr);
            vkDestroyCommandPool(device, pool, nullptr);
            vkDestroyDevice(device, nullptr);
        }
        if (instance)
            vkDestroyInstance(instance, nullptr);
    }
    bool copy(const Plane &p, Bytes &out) {
        if (retired)
            return false;
        require(out.size() == p.packed(), "short Vulkan destination");
        bool submitted = false;
        try {
            if (!initialized)
                init(p.dma);
            require(bool(fd_properties) == p.dma, "storage changed");
            Allocation src{device}, dst{device};
            make(src, p.length, VK_BUFFER_USAGE_TRANSFER_SRC_BIT, p.dma ? p.fd : -1);
            make(dst, p.packed(), VK_BUFFER_USAGE_TRANSFER_DST_BIT);
            void *map{};
            if (!p.dma) {
                success(vkMapMemory(device, src.memory, 0, p.length, 0, &map));
                auto bytes = pread(p.fd, map, p.length, 0);
                vkUnmapMemory(device, src.memory);
                require(bytes == p.length, "short stage");
            }
            success(vkResetCommandPool(device, pool, 0));
            success(vkResetFences(device, 1, &fence));
            VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
            success(vkBeginCommandBuffer(cmd, &begin));
            VkBufferMemoryBarrier ownership{VK_STRUCTURE_TYPE_BUFFER_MEMORY_BARRIER};
            ownership.srcQueueFamilyIndex = VK_QUEUE_FAMILY_FOREIGN_EXT;
            ownership.dstQueueFamilyIndex = family;
            ownership.dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT;
            ownership.buffer = src.buffer;
            ownership.size = VK_WHOLE_SIZE;
            if (p.dma)
                vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,
                                     VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0, nullptr, 1, &ownership, 0,
                                     nullptr);
            std::vector<VkBufferCopy> regions;
            for (unsigned y = 0; y < p.height; y++)
                regions.push_back({p.offset + y * p.pitch, y * p.row(), p.row()});
            vkCmdCopyBuffer(cmd, src.buffer, dst.buffer, p.height, regions.data());
            if (p.dma) {
                std::swap(ownership.srcQueueFamilyIndex, ownership.dstQueueFamilyIndex);
                std::swap(ownership.srcAccessMask, ownership.dstAccessMask);
                vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT,
                                     VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, 0, 0, nullptr, 1, &ownership,
                                     0, nullptr);
            }
            VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
            host.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
            host.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
            vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1,
                                 &host, 0, nullptr, 0, nullptr);
            success(vkEndCommandBuffer(cmd));
            VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
            submit.commandBufferCount = 1;
            submit.pCommandBuffers = &cmd;
            // No fallback or producer reuse once submission has been attempted.
            submitted = true;
            success(vkQueueSubmit(queue, 1, &submit, fence));
            auto wait = vkWaitForFences(device, 1, &fence, VK_TRUE, UINT64_MAX);
            if (wait != VK_SUCCESS && wait != VK_ERROR_DEVICE_LOST) {
                auto idle = vkDeviceWaitIdle(device);
                if (idle != VK_SUCCESS && idle != VK_ERROR_DEVICE_LOST)
                    std::_Exit(2);
            }
            success(wait);
            success(vkMapMemory(device, dst.memory, 0, p.packed(), 0, &map));
            memcpy(out.data(), map, out.size());
            vkUnmapMemory(device, dst.memory);
            return true;
        } catch (const std::runtime_error &ex) {
            retired = true;
            if (submitted)
                throw;
            fprintf(stderr, "CPU fallback: %s\n", ex.what());
            return false;
        }
    }
};

struct Observation {
    Frame frame;
    bool used_vulkan;
};
inline Observation ingest(Vulkan &vk, const spa_video_info_raw &format, const spa_buffer &buffer) {
    auto p = validate(format, buffer);
    check_storage(p);
    Frame f{p.width, p.height, p.width * 4, 0, Bytes(p.packed())};
    bool copied = vk.copy(p, f.bgra);
    if (!copied)
        cpu(p, f.bgra);
    return {std::move(f), copied};
}
} // namespace experiment
