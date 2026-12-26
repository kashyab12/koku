#import <Metal/Metal.h>
#include "diff.hpp"

#include <cstring>
#include <new>

namespace md::graphics {
namespace {

static_assert(tile == 32);
constexpr char source[] = R"(
#include <metal_stdlib>
using namespace metal;

kernel void changed(device const uint* a [[buffer(0)]],
                    device const uint* b [[buffer(1)]],
                    device uint* map [[buffer(2)]],
                    constant uint2& size [[buffer(3)]],
                    uint2 group [[threadgroup_position_in_grid]],
                    uint lane [[thread_index_in_threadgroup]]) {
    uint x = group.x * 32 + lane;
    uint top = group.y * 32;
    bool dirty = false;
    for (uint y = top; y < min(top + 32, size.y); ++y) {
        uint i = y * size.x + x;
        if (simd_any(x < size.x && a[i] != b[i])) {
            dirty = true;
            break;
        }
    }
    if (!lane) map[group.y * ((size.x + 31) / 32) + group.x] = dirty;
}
)";

class Metal final : public Workspace {
    id<MTLCommandQueue> queue_;
    id<MTLComputePipelineState> pipeline_;
    id<MTLBuffer> a_, b_, map_;
    const unsigned dimensions_[2];

    bool dispatch(Map out) noexcept override {
        @autoreleasepool {
            auto command = [queue_ commandBuffer];
            auto encoder = [command computeCommandEncoder];
            if (!encoder) return false;
            [encoder setComputePipelineState:pipeline_];
            [encoder setBuffer:a_ offset:0 atIndex:0];
            [encoder setBuffer:b_ offset:0 atIndex:1];
            [encoder setBuffer:map_ offset:0 atIndex:2];
            [encoder setBytes:dimensions_ length:sizeof dimensions_ atIndex:3];
            auto grid = MTLSizeMake((dimensions_[0] + 31) / 32,
                                    (dimensions_[1] + 31) / 32, 1);
            [encoder dispatchThreadgroups:grid threadsPerThreadgroup:MTLSizeMake(32, 1, 1)];
            [encoder endEncoding];
            [command commit];
            [command waitUntilCompleted];
            if (command.status != MTLCommandBufferStatusCompleted) return false;
            std::memcpy(out.data(), map_.contents, out.size_bytes());
            return true;
        }
    }

public:
    explicit Metal(Size size) noexcept
        : Workspace(size), dimensions_{size.width, size.height} {}

    bool prepare(Size size) noexcept {
        auto device = MTLCreateSystemDefaultDevice();
        if (!device || !device.hasUnifiedMemory) return false;
        auto library = [device newLibraryWithSource:[NSString stringWithUTF8String:source]
                                            options:nil error:nil];
        auto function = [library newFunctionWithName:@"changed"];
        if (!function) return false;
        pipeline_ = [device newComputePipelineStateWithFunction:function error:nil];
        if (pipeline_.threadExecutionWidth != tile ||
            pipeline_.maxTotalThreadsPerThreadgroup < tile) return false;
        queue_ = [device newCommandQueueWithMaxCommandBufferCount:1];
        if (!queue_) return false;
        auto bytes = size.width * size.height * 4;
        a_ = [device newBufferWithLength:bytes options:MTLResourceStorageModeShared];
        b_ = [device newBufferWithLength:bytes options:MTLResourceStorageModeShared];
        map_ = [device newBufferWithLength:size.tiles() * 4 options:MTLResourceStorageModeShared];
        return a_.contents && b_.contents && map_.contents;
    }

    std::span<std::uint8_t> before() noexcept override {
        return {static_cast<std::uint8_t*>(a_.contents), a_.length};
    }
    std::span<std::uint8_t> after() noexcept override {
        return {static_cast<std::uint8_t*>(b_.contents), b_.length};
    }
    std::size_t buffer_bytes() const noexcept override {
        return a_.allocatedSize + b_.allocatedSize + map_.allocatedSize;
    }
};

} // namespace

std::unique_ptr<Workspace> make_metal(Size size) noexcept {
    if (!size.tiles()) return {};
    @autoreleasepool {
        std::unique_ptr<Metal> workspace(new (std::nothrow) Metal(size));
        if (!workspace || !workspace->prepare(size)) return {};
        return workspace;
    }
}

} // namespace md::graphics
