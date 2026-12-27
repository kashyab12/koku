#include "../../graphics/vulkan/surface.hpp"
#include <stop_token>

namespace md::graphics {
std::stop_source late;
namespace {
struct Fault final : VulkanSurface {
    unsigned calls{};
    bool copy_pair(ID3D11Texture2D *, ID3D11Texture2D *, Map out) noexcept override {
        ++calls;
        if (calls == 3)
            return false;
        if (calls == 2)
            late.request_stop();
        for (auto &word : out)
            word = calls == 1 ? 0 : 99;
        return true;
    }
    bool produce(Producer, void *, Map) noexcept override { return false; }
};
} // namespace
std::unique_ptr<VulkanSurface> make_vulkan_surface(Size, ID3D11Device *) noexcept {
    return std::make_unique<Fault>();
}
} // namespace md::graphics
