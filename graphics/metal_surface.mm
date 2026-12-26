#import <Metal/Metal.h>
#include "metal_surface.hpp"
#include <cstring>
#include <new>

namespace md::graphics {
namespace {
static_assert(tile == 32);
constexpr char source[] = R"(
#include <metal_stdlib>
using namespace metal;
kernel void changed(texture2d<float, access::read> a [[texture(0)]],
                    texture2d<float, access::read> b [[texture(1)]],
                    device uint* map [[buffer(0)]],
                    uint2 group [[threadgroup_position_in_grid]],
                    uint lane [[thread_index_in_threadgroup]]) {
    uint x = group.x * 32 + lane;
    uint top = group.y * 32;
    bool dirty = false;
    for (uint y = top; y < min(top + 32, a.get_height()); ++y) {
        uint2 p(x, y);
        if (simd_any(x < a.get_width() && any(a.read(p) != b.read(p)))) {
            dirty = true;
            break;
        }
    }
    if (!lane) map[group.y * ((a.get_width() + 31) / 32) + group.x] = dirty;
}
)";

bool valid(Size size, CVPixelBufferRef p) noexcept {
    return p && CVPixelBufferGetPixelFormatType(p) == kCVPixelFormatType_32BGRA &&
           CVPixelBufferGetWidth(p) == size.width && CVPixelBufferGetHeight(p) == size.height &&
           CVPixelBufferGetBytesPerRow(p) >= 4 * size.width;
}

struct Read {
    CVPixelBufferRef pixel;
    explicit Read(CVPixelBufferRef p) : pixel(
        CVPixelBufferLockBaseAddress(p, kCVPixelBufferLock_ReadOnly) == kCVReturnSuccess ? p : nullptr) {}
    ~Read() {
        if (pixel) CVPixelBufferUnlockBaseAddress(pixel, kCVPixelBufferLock_ReadOnly);
    }
    Read(const Read&) = delete;
    Read& operator=(const Read&) = delete;
    Frame frame() const {
        if (!pixel) return {};
        auto bytes = static_cast<const std::uint8_t*>(CVPixelBufferGetBaseAddress(pixel));
        if (!bytes) return {};
        return {{bytes, CVPixelBufferGetDataSize(pixel)}, CVPixelBufferGetBytesPerRow(pixel)};
    }
};

// Keep both the producer's buffer and Core Video's view alive through the fence.
struct Texture {
    CVPixelBufferRef pixel;
    CVMetalTextureRef view = nullptr;
    id<MTLTexture> texture = nil;

    Texture(CVMetalTextureCacheRef cache, CVPixelBufferRef p, Size size)
        : pixel(CVPixelBufferRetain(p)) {
        if (CVMetalTextureCacheCreateTextureFromImage(nullptr, cache, p, nullptr,
                MTLPixelFormatBGRA8Unorm, size.width, size.height, 0, &view) == kCVReturnSuccess && view)
            texture = CVMetalTextureGetTexture(view);
    }
    Texture(const Texture&) = delete;
    Texture& operator=(const Texture&) = delete;
    ~Texture() {
        texture = nil;
        if (view) CFRelease(view);
        CVPixelBufferRelease(pixel);
    }
};

class Direct final : public SurfaceMetal {
    Size size_;
    id<MTLCommandQueue> queue_;
    id<MTLComputePipelineState> pipeline_;
    id<MTLBuffer> map_;
    CVMetalTextureCacheRef cache_ = nullptr;

    bool dispatch(id<MTLTexture> a, id<MTLTexture> b, Map out) {
        auto command = [queue_ commandBuffer];
        auto encoder = [command computeCommandEncoder];
        if (!encoder) return false;
        [encoder setComputePipelineState:pipeline_];
        [encoder setTexture:a atIndex:0];
        [encoder setTexture:b atIndex:1];
        [encoder setBuffer:map_ offset:0 atIndex:0];
        auto grid = MTLSizeMake((size_.width + 31) / 32, (size_.height + 31) / 32, 1);
        [encoder dispatchThreadgroups:grid threadsPerThreadgroup:MTLSizeMake(tile, 1, 1)];
        [encoder endEncoding];
        [command commit];
        [command waitUntilCompleted];
        if (command.status != MTLCommandBufferStatusCompleted) return false;
        std::memcpy(out.data(), map_.contents, out.size_bytes());
        return true;
    }

public:
    explicit Direct(Size size) : size_(size) {}
    ~Direct() override {
        if (cache_) CFRelease(cache_);
    }
    bool prepare() {
        auto device = MTLCreateSystemDefaultDevice();
        if (!device.hasUnifiedMemory) return false;
        auto library = [device newLibraryWithSource:[NSString stringWithUTF8String:source]
                                            options:nil error:nil];
        auto function = [library newFunctionWithName:@"changed"];
        if (!function) return false;
        pipeline_ = [device newComputePipelineStateWithFunction:function error:nil];
        if (pipeline_.threadExecutionWidth != tile ||
            pipeline_.maxTotalThreadsPerThreadgroup < tile) return false;
        queue_ = [device newCommandQueueWithMaxCommandBufferCount:1];
        map_ = [device newBufferWithLength:size_.tiles() * 4 options:MTLResourceStorageModeShared];
        return queue_ && map_.contents &&
            CVMetalTextureCacheCreate(nullptr, nullptr, device, nullptr, &cache_) == kCVReturnSuccess;
    }

    Result compare_pixels(CVPixelBufferRef a, CVPixelBufferRef b, Map out) noexcept override {
        if (out.size() < size_.tiles() || !valid(size_, a) || !valid(size_, b))
            return Result::invalid;
        @autoreleasepool {
            if (queue_ && CVPixelBufferGetIOSurface(a) && CVPixelBufferGetIOSurface(b)) {
                Texture left(cache_, a, size_), right(cache_, b, size_);
                if (left.texture && right.texture) {
                    if (dispatch(left.texture, right.texture, out.first(size_.tiles())))
                        return Result::accelerated;
                    queue_ = nil;
                }
            }
        }
        return graphics::compare_pixels(size_, a, b, out) == Result::cpu
            ? Result::fallback : Result::invalid;
    }
};
} // namespace

std::unique_ptr<SurfaceMetal> make_surface_metal(Size size) noexcept {
    if (!size.tiles()) return {};
    @autoreleasepool {
        std::unique_ptr<Direct> gpu(new (std::nothrow) Direct(size));
        if (!gpu || !gpu->prepare()) return {};
        return gpu;
    }
}

Result compare_pixels(Size size, CVPixelBufferRef a, CVPixelBufferRef b, Map out) noexcept {
    if (!size.tiles() || out.size() < size.tiles() || !valid(size, a) || !valid(size, b))
        return Result::invalid;
    Read left(a);
    if (a == b) return compare(size, left.frame(), left.frame(), out);
    Read right(b);
    return compare(size, left.frame(), right.frame(), out);
}

Result compare_samples(Size size, SurfaceMetal* gpu, CMSampleBufferRef a,
                       CMSampleBufferRef b, Map out) noexcept {
    if (!a || !b || !CMSampleBufferIsValid(a) || !CMSampleBufferIsValid(b) ||
        !CMSampleBufferDataIsReady(a) || !CMSampleBufferDataIsReady(b)) return Result::invalid;
    auto x = CMSampleBufferGetImageBuffer(a), y = CMSampleBufferGetImageBuffer(b);
    if (!size.tiles() || !valid(size, x) || !valid(size, y)) return Result::invalid;
    return gpu ? gpu->compare_pixels(x, y, out) : compare_pixels(size, x, y, out);
}

} // namespace md::graphics
