#import <QuartzCore/QuartzCore.h>
#import <AppKit/AppKit.h>
#import <ScreenCaptureKit/ScreenCaptureKit.h>
#include "metal_surface.hpp"
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <numeric>
#include <sys/resource.h>
#include <vector>

#ifdef NDEBUG
#error "The fixture requires assertions"
#endif

using namespace md::graphics;
using Words = std::vector<uint32_t>;
using Clock = std::chrono::steady_clock;

static long cpu() {
    rusage r{};
    assert(!getrusage(RUSAGE_SELF, &r));
    return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000L +
           r.ru_utime.tv_usec + r.ru_stime.tv_usec;
}

static CVPixelBufferRef create(md::graphics::Size s, bool surface = true, OSType format = kCVPixelFormatType_32BGRA) {
    CVPixelBufferRef p = nullptr;
    NSDictionary* attrs = surface ? @{
        (__bridge NSString*)kCVPixelBufferIOSurfacePropertiesKey: @{},
        (__bridge NSString*)kCVPixelBufferMetalCompatibilityKey: @YES
    } : nil;
    assert(!CVPixelBufferCreate(nullptr, s.width, s.height, format,
                                (__bridge CFDictionaryRef)attrs, &p));
    assert(bool(CVPixelBufferGetIOSurface(p)) == surface);
    return p;
}

static void paint(CVPixelBufferRef p, unsigned density, int pad) {
    assert(!CVPixelBufferLockBaseAddress(p, 0));
    auto stride = CVPixelBufferGetBytesPerRow(p);
    auto w = CVPixelBufferGetWidth(p), h = CVPixelBufferGetHeight(p);
    auto bytes = static_cast<uint8_t*>(CVPixelBufferGetBaseAddress(p));
    for (unsigned y = 0; y < h; ++y) {
        auto row = bytes + stride * y;
        std::memset(row, pad, stride);
        for (unsigned x = 0; x < w; ++x) {
            auto i = y / tile * ((w + 31) / tile) + x / tile;
            for (unsigned c = 0; c < 4; ++c) row[x * 4 + c] = x + y * 7 + c;
            if (density == 100 || (density && i % 10 == 0 &&
                (x % tile == 31 || x + 1 == w) && (y % tile == 31 || y + 1 == h)))
                row[x * 4 + (i / 10) % 4] ^= 1;
        }
    }
    assert(!CVPixelBufferUnlockBaseAddress(p, 0));
}

static void pack(CVPixelBufferRef p, std::span<uint8_t> dest) {
    assert(!CVPixelBufferLockBaseAddress(p, kCVPixelBufferLock_ReadOnly));
    auto bytes = static_cast<const uint8_t*>(CVPixelBufferGetBaseAddress(p));
    auto row = CVPixelBufferGetWidth(p) * 4;
    auto stride = CVPixelBufferGetBytesPerRow(p);
    for (unsigned y = 0; y < CVPixelBufferGetHeight(p); ++y)
        std::memcpy(dest.data() + row * y, bytes + stride * y, row);
    assert(!CVPixelBufferUnlockBaseAddress(p, kCVPixelBufferLock_ReadOnly));
}

static void bench(md::graphics::Size s, CVPixelBufferRef a, CVPixelBufferRef b, const char* name,
                  const Words& expected, SurfaceMetal& gpu, Workspace& staged,
                  CMSampleBufferRef first = nullptr, CMSampleBufferRef last = nullptr) {
    Words out(s.tiles() + 1);
    const char* modes[] = {"cpu", "staged", "surface", "pack_only"};
    for (int round = -4; round < 40; ++round) {
        for (int step = 0; step < 4; ++step) {
            int mode = (step + round + 4) % 4;
            std::fill(out.begin(), out.end(), 2);
            auto before = cpu();
            auto start = Clock::now();
            if (mode == 0) {
                assert((first ? compare_samples(s, nullptr, first, last, out)
                              : compare_pixels(s, a, b, out)) == Result::cpu);
            } else if (mode == 2) {
                assert((first ? compare_samples(s, &gpu, first, last, out)
                              : gpu.compare_pixels(a, b, out)) == Result::accelerated);
            } else {
                pack(first ? CMSampleBufferGetImageBuffer(first) : a, staged.before());
                pack(last ? CMSampleBufferGetImageBuffer(last) : b, staged.after());
                if (mode == 1) assert(staged.compare(out) == Result::accelerated);
            }
            double wall = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
            auto used = cpu() - before;
            if (mode != 3) assert(out.back() == 2 && std::equal(expected.begin(), expected.end(), out.begin()));
            if (round >= 0) std::printf("%s,%u,%u,%zu,%s,%d,%.2f,%ld\n", name, s.width, s.height,
                std::accumulate(expected.begin(), expected.end(), size_t{}), modes[mode], round, wall, used);
        }
    }
}

static void synthetic(md::graphics::Size s) {
    auto a = create(s), b = create(s);
    auto gpu = make_surface_metal(s);
    auto staged = make_metal(s);
    assert(gpu && staged);
    paint(a, 0, 99);
    Words expected(s.tiles());
    for (unsigned density : {0u, 10u, 100u}) {
        paint(b, density, 13);
        for (size_t i = 0; i < expected.size(); ++i)
            expected[i] = density == 100 || (density && i % 10 == 0);
        bench(s, a, b, "synthetic", expected, *gpu, *staged);
    }
    CVPixelBufferRelease(a);
    CVPixelBufferRelease(b);
}

static void checks() {
    md::graphics::Size s{65, 97};
    auto a = create(s), plain = create(s, false), bad = create(s, false, kCVPixelFormatType_32ARGB);
    auto gpu = make_surface_metal(s);
    assert(gpu && !make_surface_metal({0, 1}));
    paint(a, 0, 1);
    paint(plain, 10, 2);
    Words out(s.tiles(), 9);
    assert(gpu->compare_pixels(a, bad, out) == Result::invalid);
    assert(gpu->compare_pixels(a, nullptr, out) == Result::invalid);
    assert(gpu->compare_pixels(a, a, Map(out).first(1)) == Result::invalid);
    assert(compare_samples(s, gpu.get(), nullptr, nullptr, out) == Result::invalid);
    assert(compare_pixels({64, 97}, a, plain, out) == Result::invalid);
    assert(out == Words(s.tiles(), 9));
    assert(gpu->compare_pixels(a, plain, out) == Result::fallback);
    for (size_t i = 0; i < out.size(); ++i) assert(out[i] == (i % 10 == 0));
    assert(gpu->compare_pixels(a, a, out) == Result::accelerated);
    assert(out == Words(s.tiles()));
    CVPixelBufferRelease(a);
    CVPixelBufferRelease(plain);
    CVPixelBufferRelease(bad);
}

static void until(bool (^ready)()) {
    auto start = Clock::now();
    while (!ready()) {
        assert(Clock::now() - start < std::chrono::seconds(20));
        [[NSRunLoop mainRunLoop] runMode:NSDefaultRunLoopMode
                              beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.005]];
    }
}

using Consumer = void (^)(CMSampleBufferRef, Clock::time_point, long);

static CMSampleBufferRef capture(SCContentFilter* filter, md::graphics::Size s, Consumer consume = nil) {
    auto start = Clock::now();
    auto before = cpu();
    SCStreamConfiguration* config = [SCStreamConfiguration new];
    config.width = s.width;
    config.height = s.height;
    config.pixelFormat = kCVPixelFormatType_32BGRA;
    config.showsCursor = NO;
    config.ignoreShadowsSingleWindow = YES;
    __block CMSampleBufferRef result = nullptr;
    [SCScreenshotManager captureSampleBufferWithFilter:filter configuration:config
        completionHandler:^(CMSampleBufferRef sample, NSError* error) {
            assert(sample && !error);
            CFRetain(sample);
            if (consume) consume(sample, start, before);
            else {
                double wall = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
                std::fprintf(stderr, "capture wall_us %.2f cpu_us %ld\n", wall, cpu() - before);
            }
            dispatch_async(dispatch_get_main_queue(), ^{ result = sample; });
        }];
    until(^bool{ return result != nullptr; });
    assert(CVPixelBufferGetIOSurface(CMSampleBufferGetImageBuffer(result)));
    return result;
}

static bool blue(CMSampleBufferRef sample) {
    auto p = CMSampleBufferGetImageBuffer(sample);
    assert(!CVPixelBufferLockBaseAddress(p, kCVPixelBufferLock_ReadOnly));
    auto bytes = static_cast<const uint8_t*>(CVPixelBufferGetBaseAddress(p));
    bool ready = bytes[0] > 200 && bytes[2] < 80 && bytes[3] == 255;
    assert(!CVPixelBufferUnlockBaseAddress(p, kCVPixelBufferLock_ReadOnly));
    return ready;
}

static void fixture() {
    if (!CGPreflightScreenCaptureAccess()) {
        std::fprintf(stderr, "No existing access. Skipped fixture.\n");
        return;
    }
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
    NSWindow* window = [[NSWindow alloc] initWithContentRect:NSMakeRect(20, 20, 640, 360)
        styleMask:NSWindowStyleMaskBorderless backing:NSBackingStoreBuffered defer:NO];
    window.releasedWhenClosed = NO;
    window.ignoresMouseEvents = YES;
    window.hasShadow = NO;
    window.backgroundColor = NSColor.blueColor;
    [window orderBack:nil];
    [window display];
    [CATransaction flush];
    assert(!NSApp.active && !window.keyWindow);
    __block SCShareableContent* own = nil;
    [SCShareableContent getCurrentProcessShareableContentWithCompletionHandler:
        ^(SCShareableContent* content, NSError* error) {
            assert(content && !error);
            dispatch_async(dispatch_get_main_queue(), ^{ own = content; });
        }];
    until(^bool{ return own != nil; });
    SCWindow* target = nil;
    for (SCWindow* w in own.windows)
        if (w.windowID == window.windowNumber && w.owningApplication.processID == getpid()) target = w;
    assert(target);
    auto filter = [[SCContentFilter alloc] initWithDesktopIndependentWindow:target];
    md::graphics::Size s{1280, 720};
    auto first = capture(filter, s);
    for (int i = 0; !blue(first) && i < 5; ++i) {
        CFRelease(first);
        first = capture(filter, s);
    }
    assert(blue(first));
    NSView* patch = [[NSView alloc] initWithFrame:NSMakeRect(40, 50, 64, 64)];
    patch.wantsLayer = YES;
    patch.layer.backgroundColor = NSColor.redColor.CGColor;
    [window.contentView addSubview:patch];
    [window display];
    [CATransaction flush];
    auto last = capture(filter, s);
    assert(!NSApp.active && !window.keyWindow);
    Words expected(s.tiles());
    assert(compare_samples(s, nullptr, first, last, expected) == Result::cpu);
    auto count = std::accumulate(expected.begin(), expected.end(), 0u);
    // AppKit can finish drawing before the compositor publishes the patch.
    // Reject an unchanged observation without issuing any more drawing commands.
    for (int i = 0; count == 0 && i < 5; ++i) {
        CFRelease(last);
        last = capture(filter, s);
        assert(compare_samples(s, nullptr, first, last, expected) == Result::cpu);
        count = std::accumulate(expected.begin(), expected.end(), 0u);
    }
    std::fprintf(stderr, "dirty %u\n", count);
    assert(count >= 16 && count <= 36);
    auto gpu = make_surface_metal(s);
    auto staged = make_metal(s);
    assert(gpu && staged);
    bench(s, CMSampleBufferGetImageBuffer(first), CMSampleBufferGetImageBuffer(last),
          "window", expected, *gpu, *staged, first, last);
    // Keep the original baseline and compare a fresh screenshot on each request.
    // Measure in the callback so the run-loop handoff is outside the interval.
    CFRelease(last);
    auto direct = gpu.get();
    auto packed = staged.get();
    Words fresh(s.tiles());
    auto output = Map(fresh);
    for (int round = 0; round < 21; ++round) {
        for (int step = 0; step < 3; ++step) {
            int mode = (round + step) % 3;
            std::fill(fresh.begin(), fresh.end(), 2);
            auto next = capture(filter, s, ^(CMSampleBufferRef sample, Clock::time_point start, long before) {
                if (mode == 1) {
                    pack(CMSampleBufferGetImageBuffer(first), packed->before());
                    pack(CMSampleBufferGetImageBuffer(sample), packed->after());
                    assert(packed->compare(output) == Result::accelerated);
                } else {
                    assert(compare_samples(s, mode ? direct : nullptr, first, sample, output)
                           == (mode ? Result::accelerated : Result::cpu));
                }
                double wall = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
                auto used = cpu() - before;
                const char* modes[] = {"cpu", "staged", "surface"};
                std::printf("request,%u,%u,%u,%s,%d,%.2f,%ld\n", s.width, s.height, count,
                            modes[mode], round, wall, used);
            });
            assert(expected == fresh && !NSApp.active && !window.keyWindow);
            CFRelease(next);
        }
    }
    [window close];
    CFRelease(first);
}

int main(int argc, char** argv) {
    @autoreleasepool {
        std::puts("source,width,height,dirty_tiles,mode,round,wall_us,cpu_us");
        checks();
        if (argc == 2 && !std::strcmp(argv[1], "--window")) fixture();
        else assert(argc == 1);
        synthetic({127, 95});
        synthetic({1920, 1080});
        synthetic({3840, 2160});
    }
}
