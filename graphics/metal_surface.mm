#import <Metal/Metal.h>
#include "metal_stream_private.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <optional>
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
    // Keep only the last successful right view between adjacent stream pairs.
    bool stream_;
    std::optional<Texture> views_[2];
    unsigned prior_ = 0;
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
    explicit Direct(Size size, bool stream = false) : size_(size), stream_(stream) {}
    void discard() { views_[prior_].reset(); }
    ~Direct() override {
        discard();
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
                auto& left = views_[prior_];
                auto& right = views_[1 - prior_];
                if (!left || left->pixel != a) left.emplace(cache_, a, size_);
                right.emplace(cache_, b, size_);
                const bool ready = left->texture && right->texture;
                const bool success = ready && dispatch(left->texture, right->texture, out.first(size_.tiles()));
                left.reset();
                if (stream_ && success) prior_ = 1 - prior_;
                else right.reset();
                if (success) return Result::accelerated;
                if (ready) queue_ = nil;
            }
        }
        return graphics::compare_pixels(size_, a, b, out) == Result::cpu
            ? Result::fallback : Result::invalid;
    }
};

// Separate first-row changes from expensive last-row changes, even when
// both produce identical maps. Every route still visits every tile.
bool early(Size s, Frame a, Frame b) {
    unsigned hits = 0;
    auto cols = (s.width + tile - 1) / tile;
    auto rows = (s.height + tile - 1) / tile;
    for (unsigned i = 0; i < 12; ++i) {
        auto x = (2 * (i % 4) + 1) * cols / 8 * tile;
        auto y = (2 * (i / 4) + 1) * rows / 6 * tile;
        hits += std::memcmp(a.bgra.data() + y * a.stride + 4 * x,
                            b.bgra.data() + y * b.stride + 4 * x,
                            4 * std::min(tile, s.width - x)) != 0;
    }
    return hits >= 9;
}

template<class Device>
class Adaptive final : public SurfaceMetal {
    struct Costs {
        std::array<double, 5> times{};
        unsigned next = 0;
        bool full = false;
        void add(double ns) {
            times[next++] = ns;
            if (next == times.size()) {
                full = true;
                next = 0;
            }
        }
        double median() const {
            auto sorted = times;
            std::sort(sorted.begin(), sorted.end());
            return sorted[2];
        }
    } cpu_, gpu_;
    Size size_;
    std::unique_ptr<Device> device_;
    unsigned visits_ = 0;

    bool preferMetal() {
        // Alternate for five pairs per path, then refresh the alternative.
        if (!cpu_.full || !gpu_.full) return visits_++ % 2 == 0;
        bool faster = gpu_.median() < .95 * cpu_.median();
        return ++visits_ % 24 ? faster : !faster;
    }

public:
    Adaptive(Size size, std::unique_ptr<Device> device)
        : size_(size), device_(std::move(device)) {}

    Result compare_pixels(CVPixelBufferRef a, CVPixelBufferRef b, Map out) noexcept override {
        if (out.size() < size_.tiles() || !valid(size_, a) || !valid(size_, b))
            return Result::invalid;
        auto cpu = [&] { return graphics::compare_pixels(size_, a, b, out); };
        if (!device_) return cpu();
        if (a == b || !CVPixelBufferGetIOSurface(a) || !CVPixelBufferGetIOSurface(b)) {
            device_->discard();
            return cpu();
        }

        using Clock = std::chrono::steady_clock;
        auto start = Clock::now();
        auto elapsed = [&] {
            return std::chrono::duration<double, std::nano>(Clock::now() - start).count();
        };
        Result result = Result::invalid;
        {
            Read left(a), right(b);
            auto x = left.frame(), y = right.frame();
            auto fits = [&](Frame frame) {
                auto row = 4 * size_.width;
                return frame.stride >= row && frame.bgra.size() >= row &&
                       (frame.bgra.size() - row) / frame.stride >= size_.height - 1;
            };
            if (!fits(x) || !fits(y)) return Result::invalid;
            if (early(size_, x, y)) {
                device_->discard();
                return compare(size_, x, y, out);
            }
            if (!preferMetal()) result = compare(size_, x, y, out);
        }
        if (result == Result::cpu) {
            device_->discard();
            cpu_.add(elapsed());
            return result;
        }
        result = device_->compare_pixels(a, b, out);
        if (result == Result::accelerated) gpu_.add(elapsed());
        else {
            device_.reset();
            if (result == Result::invalid)
                return cpu() == Result::cpu ? Result::fallback : Result::invalid;
        }
        return result;
    }
};
} // namespace

std::unique_ptr<SurfaceMetal> detail::make_stream_metal(Size size) noexcept {
    if (!size.tiles() || size.width * size.height < 512 * 512) return {};
    @autoreleasepool {
        std::unique_ptr<Direct> gpu(new (std::nothrow) Direct(size, true));
        if (!gpu || !gpu->prepare()) return {};
        return std::unique_ptr<SurfaceMetal>(new (std::nothrow) Adaptive<Direct>(size, std::move(gpu)));
    }
}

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
