#include "ingest.hpp"
#include <cstdio>
#include <fcntl.h>
using namespace experiment;
int main() {
    int fd = memfd_create("fixture", MFD_CLOEXEC);
    uint8_t bytes[] = {9, 9, 9, 9, 1, 2, 3, 4, 8, 8, 8, 8, 5, 6, 7, 8};
    require(fd >= 0 && write(fd, bytes, 16) == 16, "fixture");
    spa_video_info_raw format{};
    format.format = SPA_VIDEO_FORMAT_BGRA;
    format.size = {1, 2};
    spa_chunk chunk{4, 12, 8, 0};
    spa_data data{SPA_DATA_MemFd, SPA_DATA_FLAG_READABLE, fd, 0, 16, nullptr, &chunk};
    spa_buffer buffer{0, 1, nullptr, &data};
    auto p = validate(format, buffer);
    check_storage(p);
    Bytes out(8);
    cpu(p, out);
    require(out == Bytes{1, 2, 3, 4, 5, 6, 7, 8}, "padding");
    unsigned refused = 0;
    auto rejects = [&](auto change) {
        auto f = format;
        auto c = chunk;
        auto d = data;
        d.chunk = &c;
        auto b = buffer;
        b.datas = &d;
        change(f, b, d, c);
        try {
            check_storage(validate(f, b));
        } catch (const std::runtime_error &) {
            ++refused;
            return;
        }
        throw std::runtime_error("accepted malformed buffer");
    };
    rejects([](auto &f, auto &, auto &, auto &) { f.format = SPA_VIDEO_FORMAT_RGBA; });
    rejects([](auto &f, auto &, auto &, auto &) { f.size.width = 0; });
    rejects([](auto &f, auto &, auto &, auto &) { f.size.height = UINT32_MAX; });
    rejects([](auto &, auto &b, auto &, auto &) { b.n_datas = 2; });
    rejects([](auto &, auto &b, auto &, auto &) { b.n_metas = 1; });
    rejects([](auto &, auto &, auto &d, auto &) { d.flags = 0; });
    rejects([](auto &, auto &, auto &d, auto &) { d.fd = -1; });
    rejects([](auto &, auto &, auto &d, auto &) { d.mapoffset = 1; });
    rejects([](auto &, auto &, auto &d, auto &) { d.chunk = nullptr; });
    rejects([](auto &, auto &, auto &d, auto &) { d.maxsize = 32; });
    rejects([](auto &, auto &, auto &d, auto &) { d.type = SPA_DATA_DmaBuf; });
    rejects([](auto &f, auto &, auto &d, auto &) {
        d.type = SPA_DATA_DmaBuf;
        f.flags = SPA_VIDEO_FLAG_MODIFIER;
        f.modifier = DRM_FORMAT_MOD_INVALID;
    });
    rejects([](auto &, auto &, auto &, auto &c) { c.offset = UINT32_MAX - 3; });
    rejects([](auto &, auto &, auto &, auto &c) { c.size = 11; });
    rejects([](auto &, auto &, auto &, auto &c) { c.size = UINT32_MAX; });
    rejects([](auto &, auto &, auto &, auto &c) { c.stride = -8; });
    rejects([](auto &, auto &, auto &, auto &c) { c.stride = INT_MAX - 3; });
    rejects([](auto &, auto &, auto &, auto &c) { c.flags = SPA_CHUNK_FLAG_CORRUPTED; });
    format.flags = SPA_VIDEO_FLAG_MODIFIER;
    data.type = SPA_DATA_DmaBuf;
    auto linear = validate(format, buffer);
    require(linear.dma && !sync_cpu(fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ),
            "memfd cannot sync as DMA");
    require(fcntl(fd, F_GETFD) >= 0, "borrowed descriptor closed");
    close(fd);
    printf("padding, borrowed fd, linear metadata and sync rejection passed; malformed rejected=%u\n",
           refused);
}
