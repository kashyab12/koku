#include "capture_metal.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <sys/resource.h>

#ifdef NDEBUG
#error Assertions required
#endif

using namespace md::graphics;
namespace route = md::graphics::routing;
using Clock = std::chrono::steady_clock;
using Words = std::vector<uint32_t>;

static long cpu(const rusage& r) {
    return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000L +
           r.ru_utime.tv_usec + r.ru_stime.tv_usec;
}

struct Image {
    CVPixelBufferRef pixel{};
    CMSampleBufferRef sample{};
    Image(md::graphics::Size size, unsigned density, bool surface = true, OSType format = kCVPixelFormatType_32BGRA) {
        NSDictionary* properties = surface ? @{
            (__bridge NSString*)kCVPixelBufferIOSurfacePropertiesKey: @{},
            (__bridge NSString*)kCVPixelBufferMetalCompatibilityKey: @YES
        } : nil;
        assert(!CVPixelBufferCreate(nullptr, size.width, size.height, format,
                                    (__bridge CFDictionaryRef)properties, &pixel));
        assert(bool(CVPixelBufferGetIOSurface(pixel)) == surface);
        assert(!CVPixelBufferLockBaseAddress(pixel, 0));
        auto stride = CVPixelBufferGetBytesPerRow(pixel);
        auto base = static_cast<uint8_t*>(CVPixelBufferGetBaseAddress(pixel));
        for (unsigned y = 0; y < size.height; ++y) {
            auto row = base + y * stride;
            std::memset(row, density + 1, stride);
            for (unsigned x = 0; x < size.width; ++x) {
                for (unsigned i = 0; i < 4; ++i) row[x*4+i] = x + 3*y + i;
                if (density == 100 || (density && x % 320 == 31 && y % 32 == 31))
                    row[x*4+(y/32)%4] ^= 1;
            }
        }
        assert(!CVPixelBufferUnlockBaseAddress(pixel, 0));
        CMVideoFormatDescriptionRef desc{};
        assert(!CMVideoFormatDescriptionCreateForImageBuffer(nullptr, pixel, &desc));
        CMSampleTimingInfo timing{kCMTimeInvalid, kCMTimeZero, kCMTimeInvalid};
        assert(!CMSampleBufferCreateReadyWithImageBuffer(nullptr, pixel, desc, &timing, &sample));
        CFRelease(desc);
    }
    Image(const Image&) = delete;
    ~Image() { CFRelease(sample); CFRelease(pixel); }
};

static Words audit(md::graphics::Size size, CVPixelBufferRef x, CVPixelBufferRef y) {
    Words map(size.tiles());
    assert(!CVPixelBufferLockBaseAddress(x, kCVPixelBufferLock_ReadOnly));
    assert(!CVPixelBufferLockBaseAddress(y, kCVPixelBufferLock_ReadOnly));
    auto row = [](CVPixelBufferRef p, unsigned j) {
        return static_cast<const uint8_t*>(CVPixelBufferGetBaseAddress(p)) +
               j * CVPixelBufferGetBytesPerRow(p);
    };
    for (unsigned j = 0; j < size.height; ++j)
        for (unsigned i = 0; i < size.width; ++i)
            if (std::memcmp(row(x,j)+i*4, row(y,j)+i*4, 4))
                map[j/32*((size.width+31)/32)+i/32] = 1;
    assert(!CVPixelBufferUnlockBaseAddress(y, kCVPixelBufferLock_ReadOnly));
    assert(!CVPixelBufferUnlockBaseAddress(x, kCVPixelBufferLock_ReadOnly));
    return map;
}

int main() {
    @autoreleasepool {
        md::graphics::Size size{1919,1079};
        auto start = Clock::now();
        auto gpu = make_surface_metal(size);
        auto startup = std::chrono::duration<double, std::micro>(Clock::now()-start).count();
        assert(gpu);
        Image a(size, 0);
        Words out(size.tiles()+1, 7);
        {
            route::Router r(size);
            Image wrong(size, 0, false, kCVPixelFormatType_32ARGB);
            Image resized({1920,1079}, 0);
            Image plain(size, 10, false);
            for (auto sample : {wrong.sample, resized.sample}) {
                assert(route::metal(r, size, gpu.get(), a.sample, sample, out) == Result::invalid);
                assert(out == Words(size.tiles()+1, 7));
            }
            assert(route::metal(r, size, gpu.get(), a.sample, plain.sample, out) == Result::cpu);
            auto expected = audit(size, a.pixel, plain.pixel);
            assert(std::equal(expected.begin(), expected.end(), out.begin()));
            assert(!CMSampleBufferInvalidate(plain.sample));
            assert(route::metal(r, size, gpu.get(), a.sample, plain.sample, out) == Result::invalid);
        }
        std::printf("density,round,order,variant,path,us,cpu_us,peak_rss_bytes,input_bytes,map_bytes,setup_us\n");
        for (unsigned density : {0, 10, 100}) {
            Image b(size, density);
            auto expected = audit(size, a.pixel, b.pixel);
            Words oracle(size.tiles());
            assert(compare_samples(size, nullptr, a.sample, b.sample, oracle) == Result::cpu);
            assert(oracle == expected);
            route::Router router(size);
            int accelerated = 0;
            for (int round = -6; round < 64; ++round) {
                for (int step = 0; step < 2; ++step) @autoreleasepool {
                    bool adaptive = (round + step + 6) % 2;
                    std::fill(out.begin(), out.end(), 7);
                    rusage before{}, after{};
                    assert(!getrusage(RUSAGE_SELF, &before));
                    auto t = Clock::now();
                    auto result = adaptive ? route::metal(router, size, gpu.get(), a.sample, b.sample, out)
                                           : compare_samples(size, nullptr, a.sample, b.sample, out);
                    auto us = std::chrono::duration<double, std::micro>(Clock::now()-t).count();
                    assert(!getrusage(RUSAGE_SELF, &after));
                    assert(out.back() == 7 && std::equal(expected.begin(), expected.end(), out.begin()));
                    assert(result == Result::cpu || result == Result::accelerated);
                    accelerated += result == Result::accelerated;
                    if (round >= 0)
                        std::printf("%u,%d,%d,%s,%s,%.2f,%ld,%ld,%u,%zu,%.2f\n", density, round, step,
                            adaptive ? "router" : "cpu", result == Result::cpu ? "cpu" : "metal", us,
                            cpu(after)-cpu(before), after.ru_maxrss, size.width*size.height*8,
                            size.tiles()*4, startup);
                }
            }
            assert(accelerated && accelerated < 70);
        }
    }
}
