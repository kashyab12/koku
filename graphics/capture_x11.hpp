#pragma once
#include "capture.hpp"
#include "linux/window.hpp"

namespace md::graphics::routing {
std::unique_ptr<Stream> open_x11(x11::WindowGrant, std::optional<VulkanTarget> target = VulkanTarget::hardware);
}
