#include "capture_metal.hpp"
#include "metal_stream_private.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>

using namespace md::graphics;

int main() {
    @autoreleasepool {
        md::graphics::Size size{512,512};
        assert(!WindowStream::open(nil, size, ^bool { abort(); }));
        assert(!detail::make_stream_metal({511,512}));
        auto make = [&](unsigned char value) {
            NSDictionary* properties = @{
                (__bridge NSString*)kCVPixelBufferIOSurfacePropertiesKey: @{},
                (__bridge NSString*)kCVPixelBufferMetalCompatibilityKey: @YES
            };
            CVPixelBufferRef p{};
            assert(!CVPixelBufferCreate(nullptr, size.width, size.height, kCVPixelFormatType_32BGRA,
                                        (__bridge CFDictionaryRef)properties, &p));
            assert(!CVPixelBufferLockBaseAddress(p, 0));
            auto n = CVPixelBufferGetBytesPerRow(p) * size.height;
            auto bytes = static_cast<unsigned char*>(CVPixelBufferGetBaseAddress(p));
            std::memset(bytes, 0, n);
            bytes[n - CVPixelBufferGetBytesPerRow(p) + size.width * 4 - 1] = value;
            assert(!CVPixelBufferUnlockBaseAddress(p, 0));
            return p;
        };
        auto a = make(0), b = make(1);
        auto adaptive = detail::make_stream_metal(size);
        std::vector<uint32_t> expected(size.tiles());
        expected.back() = 1;
        for (int i = 0; i < 2; ++i) {
            std::vector<uint32_t> out(size.tiles(), 7);
            auto result = adaptive ? adaptive->compare_pixels(a, b, out) : compare_pixels(size, a, b, out);
            assert(out == expected);
            if (!i && adaptive) assert(result == Result::accelerated || result == Result::fallback);
            else assert(result == Result::cpu);
            std::puts(result == Result::accelerated ? "Metal" : result == Result::cpu ? "CPU" : "fallback");
        }
        CVPixelBufferRelease(a);
        CVPixelBufferRelease(b);
    }
}
