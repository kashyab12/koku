#pragma once
#include "diff.hpp"
#include <CoreMedia/CoreMedia.h>

namespace md::graphics {

// Single-owner synchronous comparator. Borrow two complete, immutable BGRA8
// frames and a disjoint output until return. Null workspace selects CPU.
// Retain queued samples before leaving the capture callback.
class SurfaceMetal {
public:
    virtual ~SurfaceMetal() = default;
    virtual Result compare_pixels(CVPixelBufferRef, CVPixelBufferRef, Map) noexcept = 0;
};

std::unique_ptr<SurfaceMetal> make_surface_metal(Size) noexcept;
Result compare_pixels(Size, CVPixelBufferRef, CVPixelBufferRef, Map) noexcept;
Result compare_samples(Size, SurfaceMetal*, CMSampleBufferRef, CMSampleBufferRef, Map) noexcept;

} // namespace md::graphics
