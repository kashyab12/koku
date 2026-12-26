#pragma once
#import <ScreenCaptureKit/ScreenCaptureKit.h>
#include "metal_surface.hpp"
#include <chrono>

namespace md::graphics {

enum class Observation { initial, compared, timeout, cancelled, stale, failed };
struct Reading {
    Observation state;
    uint64_t display = 0; // mach absolute time
    Result path = Result::invalid;
};

// One pinned target, generation and size per lifetime. The caller revalidates
// authorization, identity and geometry, including on both sides of a read.
class WindowStream {
public:
    using Guard = bool (^)();
    using Accept = bool (^)(CVPixelBufferRef); // borrowed only during the call

    // Explicit demand. A null result means unavailable or invalid.
    static std::unique_ptr<WindowStream> open(SCWindow*, Size, Guard);
    virtual ~WindowStream() = default;

    // One serial worker outside the callback/main queues. A zero fence allows
    // the last complete frame. Otherwise require display time strictly after
    // the fence. Only compared publishes a map against the last accepted frame.
    virtual Reading read(uint64_t fence, std::chrono::milliseconds wait, Map, Accept) = 0;

    // May interrupt read from any thread. Join the reader before destruction.
    virtual void cancel() = 0;
};

} // namespace md::graphics
