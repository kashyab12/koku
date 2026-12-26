#include "surface.hpp"
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <wrl/client.h>
#include <cstring>
#include <vector>
#define VK_USE_PLATFORM_WIN32_KHR
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include "surface_spv.h"

namespace md::graphics {
namespace {
using Microsoft::WRL::ComPtr;
static_assert(tile == 32 && sizeof(Size) == 8);
constexpr auto external = VK_EXTERNAL_MEMORY_HANDLE_TYPE_D3D11_TEXTURE_BIT;
constexpr auto format = VK_FORMAT_B8G8R8A8_UNORM;
constexpr VkImageSubresourceRange color{VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};

struct Input {
    ComPtr<ID3D11Texture2D> texture;
    ComPtr<IDXGIKeyedMutex> mutex;
    VkImage image{};
    VkDeviceMemory memory{};
    VkImageView view{};
};

struct SharedHandle {
    HANDLE value{};
    ~SharedHandle() { if (value) CloseHandle(value); }
};

class Surface final : public VulkanSurface {
    Size extent;
    ComPtr<ID3D11Device> source;
    ComPtr<ID3D11DeviceContext> context;
    HMODULE library = LoadLibraryExW(L"vulkan-1.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
#define FUNCTIONS(F) \
    F(GetPhysicalDeviceProperties2) F(GetPhysicalDeviceImageFormatProperties2) \
    F(CreateImage) F(GetImageMemoryRequirements) F(BindImageMemory) F(DestroyImage) \
    F(CreateImageView) F(DestroyImageView) F(CreateSampler) F(DestroySampler) \
    F(GetDeviceProcAddr) \
    F(DestroyInstance) F(EnumeratePhysicalDevices) \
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
    F(CmdPipelineBarrier) F(EndCommandBuffer) F(CreateFence) F(DestroyFence) \
    F(ResetFences) F(QueueSubmit) F(WaitForFences)
#define DECLARE(name) PFN_vk##name name{};
    FUNCTIONS(DECLARE)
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
    VkCommandBuffer command{};
    VkFence fence{};
    PFN_vkGetMemoryWin32HandlePropertiesKHR properties{};
    Input inputs[2];
    VkSampler sampler{};
    VkBuffer output{};
    VkDeviceMemory storage{};
    void* mapped{};
    bool retired = false;

    bool import_texture(Input& input) {
        D3D11_TEXTURE2D_DESC desc{};
        desc.Width = extent.width;
        desc.Height = extent.height;
        desc.ArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
        desc.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED_NTHANDLE | D3D11_RESOURCE_MISC_SHARED_KEYEDMUTEX;
        ComPtr<IDXGIResource1> resource;
        SharedHandle handle;
        if (FAILED(source->CreateTexture2D(&desc, nullptr, &input.texture)) ||
            FAILED(input.texture.As(&input.mutex)) || FAILED(input.texture.As(&resource)) ||
            FAILED(resource->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ |
                DXGI_SHARED_RESOURCE_WRITE, nullptr, &handle.value))) return false;

        VkExternalMemoryImageCreateInfo share{VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO};
        share.handleTypes = external;
        VkImageCreateInfo image{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, &share};
        image.imageType = VK_IMAGE_TYPE_2D;
        image.format = format;
        image.extent = {extent.width, extent.height, 1};
        image.mipLevels = image.arrayLayers = 1;
        image.samples = VK_SAMPLE_COUNT_1_BIT;
        image.usage = VK_IMAGE_USAGE_SAMPLED_BIT;
        if (CreateImage(device, &image, nullptr, &input.image) != VK_SUCCESS) return false;

        VkMemoryWin32HandlePropertiesKHR types{VK_STRUCTURE_TYPE_MEMORY_WIN32_HANDLE_PROPERTIES_KHR};
        if (properties(device, external, handle.value, &types) != VK_SUCCESS) return false;
        VkMemoryRequirements req;
        GetImageMemoryRequirements(device, input.image, &req);
        VkMemoryDedicatedAllocateInfo dedicated{VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO};
        dedicated.image = input.image;
        VkImportMemoryWin32HandleInfoKHR win{VK_STRUCTURE_TYPE_IMPORT_MEMORY_WIN32_HANDLE_INFO_KHR,
                                             &dedicated, external, handle.value};
        VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, &win};
        alloc.allocationSize = req.size;
        for (unsigned i = 0; i < memory.memoryTypeCount; ++i) {
            if (!(req.memoryTypeBits & types.memoryTypeBits & (1u << i))) continue;
            alloc.memoryTypeIndex = i;
            if (AllocateMemory(device, &alloc, nullptr, &input.memory) != VK_SUCCESS ||
                BindImageMemory(device, input.image, input.memory, 0) != VK_SUCCESS) return false;
            VkImageViewCreateInfo view{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
            view.image = input.image;
            view.format = format;
            view.viewType = VK_IMAGE_VIEW_TYPE_2D;
            view.subresourceRange = color;
            return CreateImageView(device, &view, nullptr, &input.view) == VK_SUCCESS;
        }
        return false;
    }

    bool allocate() {
        VkDeviceSize length = extent.tiles() * 4;
        VkBufferCreateInfo info{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        info.size = length;
        info.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
        if (CreateBuffer(device, &info, nullptr, &output) != VK_SUCCESS) return false;
        VkMemoryRequirements req;
        GetBufferMemoryRequirements(device, output, &req);
        const auto flags = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        for (unsigned i = 0; i < memory.memoryTypeCount; ++i) {
            if (!(req.memoryTypeBits & (1u << i)) ||
                (memory.memoryTypes[i].propertyFlags & flags) != flags) continue;
            VkMemoryAllocateInfo alloc{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
            alloc.allocationSize = req.size;
            alloc.memoryTypeIndex = i;
            if (AllocateMemory(device, &alloc, nullptr, &storage) != VK_SUCCESS)
                return false;
            return BindBufferMemory(device, output, storage, 0) == VK_SUCCESS &&
                   MapMemory(device, storage, 0, length, 0, &mapped) == VK_SUCCESS;
        }
        return false;
    }

    void transfer(unsigned family, bool acquire) {
        VkImageMemoryBarrier images[2]{};
        for (unsigned i = 0; i < 2; ++i) {
            auto& barrier = images[i];
            barrier.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER;
            barrier.srcQueueFamilyIndex = acquire ? VK_QUEUE_FAMILY_EXTERNAL : family;
            barrier.dstQueueFamilyIndex = acquire ? family : VK_QUEUE_FAMILY_EXTERNAL;
            barrier.oldLayout = barrier.newLayout = VK_IMAGE_LAYOUT_GENERAL;
            barrier.image = inputs[i].image;
            barrier.subresourceRange = color;
            if (acquire) barrier.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
            else barrier.srcAccessMask = VK_ACCESS_SHADER_READ_BIT;
        }
        CmdPipelineBarrier(command, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                           VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, nullptr, 0, nullptr, 2, images);
    }

    bool record(unsigned family) {
        VkCommandPoolCreateInfo pool{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
        pool.queueFamilyIndex = family;
        if (CreateCommandPool(device, &pool, nullptr, &commands) != VK_SUCCESS) return false;
        VkCommandBufferAllocateInfo alloc{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
        alloc.commandPool = commands;
        alloc.commandBufferCount = 1;
        if (AllocateCommandBuffers(device, &alloc, &command) != VK_SUCCESS) return false;

        VkDescriptorPoolSize capacity[] = {{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1},
                                           {VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 2}};
        VkDescriptorPoolCreateInfo poolInfo{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
        poolInfo.maxSets = 1;
        poolInfo.poolSizeCount = 2;
        poolInfo.pPoolSizes = capacity;
        if (CreateDescriptorPool(device, &poolInfo, nullptr, &descriptors) != VK_SUCCESS)
            return false;
        VkDescriptorSet set;
        VkDescriptorSetAllocateInfo sets{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
        sets.descriptorPool = descriptors;
        sets.descriptorSetCount = 1;
        sets.pSetLayouts = &bindings;
        if (AllocateDescriptorSets(device, &sets, &set) != VK_SUCCESS) return false;
        for (unsigned i = 0; i < 3; ++i) {
            VkDescriptorBufferInfo view{output, 0, VK_WHOLE_SIZE};
            VkWriteDescriptorSet write{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
            write.dstSet = set;
            write.dstBinding = i;
            write.descriptorCount = 1;
            VkDescriptorImageInfo sampled{sampler, i < 2 ? inputs[i].view : VK_NULL_HANDLE,
                                          VK_IMAGE_LAYOUT_GENERAL};
            write.descriptorType = i < 2 ? VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER
                                         : VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            write.pImageInfo = &sampled;
            write.pBufferInfo = &view;
            UpdateDescriptorSets(device, 1, &write, 0, nullptr);
        }

        VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        if (BeginCommandBuffer(command, &begin) != VK_SUCCESS) return false;
        transfer(family, true);
        CmdBindPipeline(command, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
        CmdBindDescriptorSets(command, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 1,
                              &set, 0, nullptr);
        CmdPushConstants(command, layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(Size), &extent);
        CmdDispatch(command, (extent.width + 31) / 32, (extent.height + 31) / 32, 1);
        transfer(family, false);
        VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        barrier.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT;
        barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        CmdPipelineBarrier(command, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                           VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &barrier, 0, nullptr, 0, nullptr);
        VkFenceCreateInfo sync{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
        return EndCommandBuffer(command) == VK_SUCCESS &&
               CreateFence(device, &sync, nullptr, &fence) == VK_SUCCESS;
    }

    bool prepare(unsigned family) {
        VkDescriptorSetLayoutBinding slots[3]{};
        for (unsigned i = 0; i < 3; ++i)
            slots[i] = {i, i < 2 ? VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER
                                : VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
                        1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
        VkDescriptorSetLayoutCreateInfo spec{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
        spec.bindingCount = 3;
        spec.pBindings = slots;
        if (CreateDescriptorSetLayout(device, &spec, nullptr, &bindings) != VK_SUCCESS)
            return false;
        VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(Size)};
        VkPipelineLayoutCreateInfo params{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
        params.setLayoutCount = params.pushConstantRangeCount = 1;
        params.pSetLayouts = &bindings;
        params.pPushConstantRanges = &range;
        if (CreatePipelineLayout(device, &params, nullptr, &layout) != VK_SUCCESS) return false;
        VkShaderModuleCreateInfo code{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
        code.codeSize = sizeof(surface_spv);
        code.pCode = surface_spv;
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
        VkDeviceMemory pair[] = {inputs[0].memory, inputs[1].memory};
        uint64_t ready[] = {1, 1}, free[] = {0, 0};
        uint32_t timeouts[] = {INFINITE, INFINITE};
        VkWin32KeyedMutexAcquireReleaseInfoKHR keys{
            VK_STRUCTURE_TYPE_WIN32_KEYED_MUTEX_ACQUIRE_RELEASE_INFO_KHR,
            nullptr, 2, pair, ready, timeouts, 2, pair, free};
        work.pNext = &keys;
        work.commandBufferCount = 1;
        work.pCommandBuffers = &command;
        if (ResetFences(device, 1, &fence) != VK_SUCCESS ||
            QueueSubmit(queue, 1, &work, fence) != VK_SUCCESS) return false;
        if (WaitForFences(device, 1, &fence, VK_TRUE, UINT64_MAX) != VK_SUCCESS) {
            DeviceWaitIdle(device);
            return false;
        }
        std::memcpy(out.data(), mapped, out.size_bytes());
        return true;
    }

    bool compatible(ID3D11Texture2D* texture) const {
        if (!texture) return false;
        ComPtr<ID3D11Device> owner;
        texture->GetDevice(&owner);
        D3D11_TEXTURE2D_DESC desc;
        texture->GetDesc(&desc);
        return source.Get() == owner.Get() && desc.Width == extent.width &&
               desc.Height == extent.height && desc.Format == DXGI_FORMAT_B8G8R8A8_UNORM &&
               desc.SampleDesc.Count == 1 && !desc.SampleDesc.Quality &&
               desc.ArraySize == 1 && desc.MipLevels == 1 &&
               desc.Usage == D3D11_USAGE_DEFAULT && !desc.MiscFlags;
    }

public:
    Surface(Size size, ID3D11Device* owner) : extent(size), source(owner) {}

    bool copy_pair(ID3D11Texture2D* a, ID3D11Texture2D* b, Map out) noexcept override {
        if (!compatible(a) || !compatible(b)) return false;
        struct Copy { ID3D11DeviceContext* ctx; ID3D11Texture2D *a, *b; };
        Copy copy{context.Get(), a, b};
        return produce([](void* data, ID3D11Texture2D* x, ID3D11Texture2D* y) noexcept {
            auto& c = *static_cast<Copy*>(data);
            c.ctx->CopyResource(x, c.a);
            c.ctx->CopyResource(y, c.b);
            return true;
        }, &copy, out);
    }

    bool produce(Producer fill, void* data, Map out) noexcept override {
        if (retired || !fill || out.size() < extent.tiles()) return false;
        retired = true;
        if (inputs[0].mutex->AcquireSync(0, 1000) != S_OK) return false;
        if (inputs[1].mutex->AcquireSync(0, 1000) != S_OK) {
            inputs[0].mutex->ReleaseSync(0);
            return false;
        }
        bool valid = fill(data, inputs[0].texture.Get(), inputs[1].texture.Get());
        auto a = inputs[0].mutex->ReleaseSync(1);
        auto b = inputs[1].mutex->ReleaseSync(1);
        context->Flush();
        if (!valid || a != S_OK || b != S_OK || FAILED(source->GetDeviceRemovedReason()) ||
            !dispatch(out.first(extent.tiles()))) return false;
        retired = false;
        return true;
    }

    bool initialize() {
        if (!library) return false;
        source->GetImmediateContext(&context);
        ComPtr<IDXGIDevice> dx;
        ComPtr<IDXGIAdapter> adapter;
        DXGI_ADAPTER_DESC desc;
        if (FAILED(source.As(&dx)) || FAILED(dx->GetAdapter(&adapter)) ||
            FAILED(adapter->GetDesc(&desc))) return false;
        auto get = reinterpret_cast<PFN_vkGetInstanceProcAddr>(
            GetProcAddress(library, "vkGetInstanceProcAddr"));
        if (!get) return false;
        auto create = reinterpret_cast<PFN_vkCreateInstance>(get(nullptr, "vkCreateInstance"));
        VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
        app.apiVersion = VK_API_VERSION_1_1;
        VkInstanceCreateInfo info{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
        info.pApplicationInfo = &app;
        if (!create || create(&info, nullptr, &instance) != VK_SUCCESS) return false;
#define LOAD(name) if (!(name = reinterpret_cast<PFN_vk##name>(get(instance, "vk" #name)))) return false;
        FUNCTIONS(LOAD)
#undef LOAD
#undef FUNCTIONS
        unsigned count = 0;
        if (EnumeratePhysicalDevices(instance, &count, nullptr) != VK_SUCCESS || !count)
            return false;
        std::vector<VkPhysicalDevice> devices(count);
        if (EnumeratePhysicalDevices(instance, &count, devices.data()) != VK_SUCCESS) return false;
        for (auto gpu : devices) {
            VkPhysicalDeviceIDProperties id{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};
            VkPhysicalDeviceProperties2 props{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, &id};
            GetPhysicalDeviceProperties2(gpu, &props);
            if (props.properties.apiVersion < VK_API_VERSION_1_1 || !id.deviceLUIDValid ||
                id.deviceNodeMask != 1 ||
                std::memcmp(id.deviceLUID, &desc.AdapterLuid, sizeof(LUID))) continue;

            VkPhysicalDeviceExternalImageFormatInfo handle{
                VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO, nullptr, external};
            VkPhysicalDeviceImageFormatInfo2 query{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2,
                &handle, format, VK_IMAGE_TYPE_2D, VK_IMAGE_TILING_OPTIMAL, VK_IMAGE_USAGE_SAMPLED_BIT};
            VkExternalImageFormatProperties support{VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES};
            VkImageFormatProperties2 result{VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2, &support};
            if (GetPhysicalDeviceImageFormatProperties2(gpu, &query, &result) != VK_SUCCESS ||
                !(support.externalMemoryProperties.externalMemoryFeatures &
                  VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT)) return false;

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
                const char* extensions[] = {VK_KHR_EXTERNAL_MEMORY_WIN32_EXTENSION_NAME,
                                             VK_KHR_WIN32_KEYED_MUTEX_EXTENSION_NAME};
                VkDeviceCreateInfo request{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
                request.queueCreateInfoCount = 1;
                request.pQueueCreateInfos = &q;
                request.enabledExtensionCount = 2;
                request.ppEnabledExtensionNames = extensions;
                if (CreateDevice(gpu, &request, nullptr, &device) != VK_SUCCESS) return false;
                GetDeviceQueue(device, i, 0, &queue);
                GetPhysicalDeviceMemoryProperties(gpu, &memory);
                properties = reinterpret_cast<PFN_vkGetMemoryWin32HandlePropertiesKHR>(
                    GetDeviceProcAddr(device, "vkGetMemoryWin32HandlePropertiesKHR"));
                VkSamplerCreateInfo sample{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};
                return properties && import_texture(inputs[0]) && import_texture(inputs[1]) && allocate() &&
                       CreateSampler(device, &sample, nullptr, &sampler) == VK_SUCCESS && prepare(i);
            }
        }
        return false;
    }

    ~Surface() override {
        if (device) {
            DestroyFence(device, fence, nullptr);
            DestroyCommandPool(device, commands, nullptr);
            DestroyDescriptorPool(device, descriptors, nullptr);
            DestroyPipeline(device, pipeline, nullptr);
            DestroyPipelineLayout(device, layout, nullptr);
            DestroyDescriptorSetLayout(device, bindings, nullptr);
            DestroySampler(device, sampler, nullptr);
            for (auto& input : inputs) {
                DestroyImageView(device, input.view, nullptr);
                DestroyImage(device, input.image, nullptr);
                FreeMemory(device, input.memory, nullptr);
            }
            if (mapped) UnmapMemory(device, storage);
            DestroyBuffer(device, output, nullptr);
            FreeMemory(device, storage, nullptr);
            DestroyDevice(device, nullptr);
        }
        if (instance && DestroyInstance) DestroyInstance(instance, nullptr);
        if (library) FreeLibrary(library);
    }
};
} // namespace

std::unique_ptr<VulkanSurface> make_vulkan_surface(Size size, ID3D11Device* owner) noexcept {
    if (!owner || !size.tiles()) return {};
    try {
        auto pair = std::make_unique<Surface>(size, owner);
        if (pair->initialize()) return pair;
    } catch (const std::bad_alloc&) {}
    return {};
}
} // namespace md::graphics
