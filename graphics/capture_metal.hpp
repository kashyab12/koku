#pragma once
#include "capture.hpp"
#include "window_stream.hpp"

namespace md::graphics::routing {
inline Result metal(Router& router, Size size, SurfaceMetal* gpu,
                    CMSampleBufferRef a, CMSampleBufferRef b, Map out) {
    auto shared = [](CMSampleBufferRef sample) {
        if (!sample || !CMSampleBufferIsValid(sample) || !CMSampleBufferDataIsReady(sample))
            return false;
        auto image = CMSampleBufferGetImageBuffer(sample);
        return image && CVPixelBufferGetIOSurface(image);
    };
    bool resident = shared(a) && shared(b);
    return router.compare({resident ? Storage::shared : Storage::host, 0, 0}, out,
        resident && gpu, [&] { return compare_samples(size, nullptr, a, b, out); },
        [&] { return compare_samples(size, gpu, a, b, out); });
}

std::unique_ptr<Stream> open_metal(SCWindow*, Size, WindowStream::Guard, WindowStream::Accept);
}
