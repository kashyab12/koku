#import <Metal/Metal.h>
#include "metal_sessions.hpp"
#include <algorithm>
#include <mutex>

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

id<MTLComputePipelineState> compile_pipeline() noexcept {
    auto device = MTLCreateSystemDefaultDevice();
    if (!device || !device.hasUnifiedMemory) return nil;
    auto library = [device newLibraryWithSource:[NSString stringWithUTF8String:source]
                                        options:nil error:nil];
    auto function = [library newFunctionWithName:@"changed"];
    if (!function) return nil;
    auto pipeline = [device newComputePipelineStateWithFunction:function error:nil];
    if (pipeline.threadExecutionWidth != tile ||
        pipeline.maxTotalThreadsPerThreadgroup < tile) return nil;
    return pipeline;
}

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

    bool prepare(Size size, id<MTLComputePipelineState> pipeline) noexcept {
        pipeline_ = pipeline;
        auto device = pipeline.device;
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
        if (!workspace || !workspace->prepare(size, compile_pipeline())) return {};
        return workspace;
    }
}

struct MetalBudget::State {
    const Usage limits;
    std::mutex mutex;
    Usage used;
    bool initialized = false;
    id<MTLComputePipelineState> pipeline = nil;

    explicit State(Usage limits) : limits(limits) {}

    // Serialize admission through measurement. Dispatch and waits never hold this lock.
    std::unique_ptr<Workspace> acquire(Size size, bool& retired) {
        std::lock_guard lock(mutex);
        const auto room = limits.bytes - used.bytes;
        const auto frame = size.width * size.height * 4;
        const auto map = size.tiles() * 4;
        if (used.workspaces >= limits.workspaces || room < 2 * frame + map) return {};
        @autoreleasepool {
            if (!initialized) {
                pipeline = compile_pipeline();
                initialized = true;
            }
            if (!pipeline) {
                retired = true;
                return {};
            }
            auto estimate = [&](NSUInteger bytes) {
                return [pipeline.device heapBufferSizeAndAlignWithLength:bytes
                    options:MTLResourceStorageModeShared].size;
            };
            const auto output = estimate(map);
            if (output > room || estimate(frame) > (room - output) / 2) return {};
            std::unique_ptr<Metal> pair(new (std::nothrow) Metal(size));
            if (!pair || !pair->prepare(size, pipeline)) {
                retired = true;
                return {};
            }
            auto bytes = pair->buffer_bytes();
            if (bytes > room) return {};
            used.bytes += bytes;
            ++used.workspaces;
            return pair;
        }
    }
};

MetalBudget::MetalBudget(Usage limits) : state_(std::make_shared<State>(limits)) {}

MetalBudget::Usage MetalBudget::usage() const {
    std::lock_guard lock(state_->mutex);
    return state_->used;
}

MetalSession::~MetalSession() { release(); }

void MetalSession::release() noexcept {
    if (!workspace_) return;
    auto bytes = workspace_->buffer_bytes();
    workspace_.reset();
    std::lock_guard lock(state_->mutex);
    state_->used.bytes -= bytes;
    --state_->used.workspaces;
}

void MetalSession::cancel() noexcept {
    cancelled_ = true;
    release();
    std::vector<std::uint32_t>().swap(scratch_);
}

bool MetalSession::prepare(Size size) {
    if (cancelled_) return false;
    if (size.width != size_.width || size.height != size_.height) {
        release();
        size_ = size;
    }
    if (!workspace_ && !retired_ && size.tiles()) workspace_ = state_->acquire(size, retired_);
    return bool(workspace_);
}

bool MetalSession::stopped(std::stop_token stop) noexcept {
    if (stop.stop_requested()) cancel();
    return cancelled_;
}

Result MetalSession::compare(Size size, Pixels a, Pixels b, Map out, std::stop_token stop) {
    if (stopped(stop)) return Result::invalid;
    const auto count = size.tiles();
    const auto stride = size.width * 4;
    const auto bytes = stride * size.height;
    if (!count || out.size() < count || a.size() != bytes || b.size() != bytes) {
        release();
        return Result::invalid;
    }
    prepare(size);
    if (stopped(stop)) return Result::invalid;
    scratch_.resize(count);
    if (!workspace_)
        return publish(graphics::compare(size, {a, stride}, {b, stride}, scratch_), out, stop);
    std::memcpy(workspace_->before().data(), a.data(), bytes);
    std::memcpy(workspace_->after().data(), b.data(), bytes);
    return dispatch(out, stop);
}

Result MetalSession::dispatch(Map out, std::stop_token stop) {
    if (stopped(stop)) return Result::invalid;
    auto result = workspace_->compare(scratch_);
    if (result != Result::accelerated) {
        retired_ = true;
        release();
    }
    return publish(result, out, stop);
}

Result MetalSession::publish(Result result, Map out, std::stop_token stop) {
    if (stopped(stop) || result == Result::invalid) return Result::invalid;
    std::copy(scratch_.begin(), scratch_.end(), out.begin());
    return result;
}

} // namespace md::graphics
