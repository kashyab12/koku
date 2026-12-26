#pragma once
#include "../diff.hpp"

struct ID3D11Device;
struct ID3D11Texture2D;

namespace md::graphics {

// A synchronous single-owner workspace for one D3D11 immediate context.
// The callback borrows two mutex-owned textures only until it returns.
// Initialize both completely on the first call. Later calls may reuse
// unchanged contents. Never retain the textures or reenter the workspace.
class VulkanSurface {
public:
    using Producer = bool (*)(void*, ID3D11Texture2D*, ID3D11Texture2D*) noexcept;
    virtual ~VulkanSurface() = default;
    // A failed producer or handoff retires the workspace. On false the map
    // is untouched. Keep independent originals for CPU fallback.
    virtual bool produce(Producer, void*, Map) noexcept = 0;
    // For ordinary same-device BGRA8 capture frames. Copies both on GPU.
    virtual bool copy_pair(ID3D11Texture2D*, ID3D11Texture2D*, Map) noexcept = 0;
};

std::unique_ptr<VulkanSurface> make_vulkan_surface(Size, ID3D11Device*) noexcept;

} // namespace md::graphics
