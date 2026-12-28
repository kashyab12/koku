#pragma once
#include "capture.hpp"
#include "windows-stream/stream.hpp"

namespace md::graphics::routing {
std::unique_ptr<Stream> open_windows(IDXGISwapChain*, windows::Source, unsigned x, unsigned y,
                                     Size requested, bool tryVulkan = true);
}
