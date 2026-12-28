#include "capture_metal.hpp"
#include "metal_stream_private.hpp"
#include <condition_variable>
#include <mutex>
#include <algorithm>

using namespace md::graphics;

namespace {
struct Slot {
    std::mutex mutex;
    std::condition_variable ready;
    id latest = nil;
    uint64_t display = 0;
    Observation state = Observation::initial;
    void stop(Observation reason) {
        std::lock_guard lock(mutex);
        if (state != Observation::initial) return;
        state = reason;
        latest = nil;
        ready.notify_all();
    }
};
}

@interface MDWindowSlot : NSObject <SCStreamOutput, SCStreamDelegate> {
@public
    Slot slot;
}
@end

@implementation MDWindowSlot
- (void)stream:(SCStream*)stream didStopWithError:(NSError*)error {
    slot.stop(Observation::failed);
}
- (void)stream:(SCStream*)stream didOutputSampleBuffer:(CMSampleBufferRef)sample
        ofType:(SCStreamOutputType)type {
    @autoreleasepool {
        if (type != SCStreamOutputTypeScreen) return;
        if (!CMSampleBufferIsValid(sample)) return slot.stop(Observation::failed);
        NSArray* info = (__bridge NSArray*)CMSampleBufferGetSampleAttachmentsArray(sample, false);
        NSNumber* status = info.firstObject[SCStreamFrameInfoStatus];
        if (!status) return slot.stop(Observation::failed);
        if (status.integerValue == SCFrameStatusIdle || status.integerValue == SCFrameStatusStarted) return;
        if (status.integerValue != SCFrameStatusComplete) return slot.stop(Observation::stale);
        uint64_t when = [info.firstObject[SCStreamFrameInfoDisplayTime] unsignedLongLongValue];
        if (!when || !CMSampleBufferDataIsReady(sample) || !CMSampleBufferGetImageBuffer(sample))
            return slot.stop(Observation::failed);
        std::lock_guard lock(slot.mutex);
        if (slot.state != Observation::initial || when <= slot.display) return;
        slot.latest = (__bridge id)sample;
        slot.display = when;
        slot.ready.notify_one();
    }
}
@end

namespace md::graphics {
namespace {
class Session final : public WindowStream {
    MDWindowSlot* sink;
    SCStream* stream = nil;
    std::once_flag stopped;
    Guard valid;
    Size size;
    std::unique_ptr<SurfaceMetal> gpu;
    std::vector<uint32_t> pending;
    id baseline = nil;

public:
    Session(Size s, Guard guard, MDWindowSlot* output, std::unique_ptr<SurfaceMetal> device)
        : sink(output), valid([guard copy]), size(s), gpu(std::move(device)), pending(s.tiles()) {}
    bool start(SCWindow* window) {
        auto filter = [[SCContentFilter alloc] initWithDesktopIndependentWindow:window];
        auto config = [SCStreamConfiguration new];
        config.width = size.width;
        config.height = size.height;
        config.pixelFormat = kCVPixelFormatType_32BGRA;
        config.showsCursor = NO;
        config.includeChildWindows = NO;
        config.ignoreShadowsSingleWindow = YES;
        // At most baseline, in-flight and latest held by us. Leave producer room.
        config.queueDepth = 5;
        config.minimumFrameInterval = CMTimeMake(1, 120);
        auto output = sink;
        stream = [[SCStream alloc] initWithFilter:filter configuration:config delegate:output];
        auto queue = dispatch_queue_create("md.window.frames", DISPATCH_QUEUE_SERIAL);
        if (![stream addStreamOutput:output type:SCStreamOutputTypeScreen
                  sampleHandlerQueue:queue error:nil]) return false;
        [stream startCaptureWithCompletionHandler:^(NSError* error) {
            if (error) output->slot.stop(Observation::failed);
        }];
        return true;
    }

    void cancel() override {
        sink->slot.stop(Observation::cancelled);
        std::call_once(stopped, [this] {
            [stream removeStreamOutput:sink type:SCStreamOutputTypeScreen error:nil];
            [stream stopCaptureWithCompletionHandler:nil];
        });
    }
    ~Session() override {
        cancel();
    }

    Reading read(uint64_t fence, std::chrono::milliseconds wait, Map out, Accept accept) override {
        using Clock = std::chrono::steady_clock;
        if (out.size() < size.tiles() || !accept || wait.count() < 0 ||
            wait > std::chrono::minutes(1)) return {Observation::failed};
        auto deadline = Clock::now() + wait;
        auto& box = sink->slot;
        for (;;) @autoreleasepool {
            if (!valid()) box.stop(Observation::stale);
            std::unique_lock lock(box.mutex);
            if (!box.ready.wait_until(lock, deadline, [&] {
                return box.state != Observation::initial || box.display > fence;
            })) {
                lock.unlock();
                if (!valid()) box.stop(Observation::stale);
                lock.lock();
                return {box.state == Observation::initial ? Observation::timeout : box.state};
            }
            if (box.state != Observation::initial) return {box.state};
            id candidate = box.latest;
            fence = box.display;
            lock.unlock();
            // Authorization can lapse while waiting for the next frame.
            if (!valid()) {
                box.stop(Observation::stale);
                return {Observation::stale};
            }
            auto sample = (__bridge CMSampleBufferRef)candidate;
            auto pixel = CMSampleBufferGetImageBuffer(sample);
            if (CVPixelBufferGetWidth(pixel) != size.width || CVPixelBufferGetHeight(pixel) != size.height ||
                CVPixelBufferGetPixelFormatType(pixel) != kCVPixelFormatType_32BGRA) {
                box.stop(Observation::stale);
                return {Observation::stale};
            }
            if (!accept(pixel)) {
                if (Clock::now() >= deadline) return {Observation::timeout};
                continue;
            }
            Result path = Result::invalid;
            if (candidate == baseline) {
                // The exact same retained sample is immutable.
                std::fill(pending.begin(), pending.end(), 0u);
                path = Result::cpu;
            } else if (baseline) {
                auto prior = (__bridge CMSampleBufferRef)baseline;
                path = compare_samples(size, gpu.get(), prior, sample, pending);
            }
            if (baseline && path == Result::invalid) box.stop(Observation::failed);
            if (!valid()) box.stop(Observation::stale);
            lock.lock();
            if (box.state != Observation::initial) return {box.state};
            auto result = baseline ? Observation::compared : Observation::initial;
            if (baseline) std::copy(pending.begin(), pending.end(), out.begin());
            baseline = candidate;
            return {result, fence, path};
        }
    }
};
}

static std::unique_ptr<WindowStream> startStream(SCWindow* window, Size size,
                                                 WindowStream::Guard guard, bool adaptive) {
    if (!window || !size.tiles() || !guard || !CGPreflightScreenCaptureAccess() || !guard()) return {};
    auto gpu = adaptive ? detail::make_stream_metal(size) : make_surface_metal(size);
    if (!guard()) return {};
    auto session = std::make_unique<Session>(size, guard, [MDWindowSlot new], std::move(gpu));
    if (!session->start(window)) return {};
    return session;
}

std::unique_ptr<WindowStream> WindowStream::open(SCWindow* window, Size size, Guard guard) {
    return startStream(window, size, guard, false);
}

std::unique_ptr<routing::Stream> routing::open_metal(SCWindow* window, Size size,
                                                     WindowStream::Guard guard,
                                                     WindowStream::Accept accept) {
    if (!accept) return {};
    auto stream = startStream(window, size, guard, true);
    if (!stream) return {};
    return wrap(size, [s = std::move(stream), accept = [accept copy]](
        Request req, Map out, std::stop_token stop) -> routing::Reading {
        if (req.sequence || req.wait.count() < 0 || req.wait > std::chrono::minutes(1))
            return {State::invalid};
        std::stop_callback cancel(stop, [&] { s->cancel(); });
        auto r = s->read(req.after, req.wait, out, accept);
        switch (r.state) {
            case Observation::initial: return {State::initial, Result::invalid, r.display};
            case Observation::compared: return {State::compared, r.path, r.display};
            case Observation::timeout: return {State::pending};
            case Observation::stale: return {State::stale};
            case Observation::cancelled: return {State::cancelled};
            case Observation::failed: return {State::failed};
        }
    });
}
}
