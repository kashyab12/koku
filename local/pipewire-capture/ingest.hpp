#pragma once
#include <cstdint>
#include <vector>
#include <cstring>
#include <stdexcept>
#include <cerrno>
#include <climits>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <poll.h>
#include <linux/dma-buf.h>
#include <spa/buffer/buffer.h>
#include <spa/param/video/raw.h>
#include <drm_fourcc.h>

namespace experiment {
using Bytes = std::vector<uint8_t>;
struct Frame {
    uint32_t width, height, stride;
    uint64_t sequence;
    Bytes bgra;
};
inline void require(bool ok, const char *why) {
    if (!ok)
        throw std::runtime_error(why);
}
struct Plane {
    uint32_t width, height, pitch, offset, length;
    int fd;
    bool dma;
    size_t row() const { return width * 4; }
    size_t packed() const { return row() * height; }
};
inline Plane validate(const spa_video_info_raw &f, const spa_buffer &b) {
    auto [w, h] = f.size;
    require(f.format == SPA_VIDEO_FORMAT_BGRA && w && h && w <= 4096 && h <= 4096 &&
                f.interlace_mode == SPA_VIDEO_INTERLACE_MODE_PROGRESSIVE,
            "expected progressive BGRA8");
    require(b.n_datas == 1 && b.datas &&
                (!b.n_metas || (b.n_metas == 1 && b.metas && b.metas->type == SPA_META_Busy)),
            "single plane with only busy metadata required");
    auto &d = b.datas[0];
    bool dma = d.type == SPA_DATA_DmaBuf;
    require((dma || d.type == SPA_DATA_MemFd) && d.fd >= 0 && d.fd <= INT_MAX &&
                (d.flags & SPA_DATA_FLAG_READABLE),
            "unreadable storage");
    require(f.flags == (dma ? SPA_VIDEO_FLAG_MODIFIER : SPA_VIDEO_FLAG_NONE) &&
                (!dma || f.modifier == DRM_FORMAT_MOD_LINEAR),
            "storage/modifier mismatch");
    require(d.chunk && !d.chunk->flags && !d.mapoffset && d.maxsize && d.maxsize <= 128 * 1024 * 1024,
            "invalid chunk or allocation");
    auto c = *d.chunk;
    require(c.stride >= int(w * 4) && !(c.stride % 4) && !(c.offset % 4) && c.offset <= d.maxsize &&
                c.size <= d.maxsize - c.offset && uint64_t(c.stride) * (h - 1) + w * 4 <= c.size,
            "invalid row bounds");
    return {w, h, uint32_t(c.stride), c.offset, d.maxsize, int(d.fd), dma};
}
inline bool sync_cpu(int fd, uint64_t flags) {
    dma_buf_sync s{flags};
    int rc;
    do {
        rc = ioctl(fd, DMA_BUF_IOCTL_SYNC, &s);
    } while (rc < 0 && errno == EINTR);
    return !rc;
}
inline void check_storage(const Plane &p) {
    if (p.dma) {
        pollfd watch{p.fd, POLLIN, 0};
        require(poll(&watch, 1, 100) == 1 && watch.revents == POLLIN, "DMA writer not ready");
        auto size = lseek(p.fd, 0, SEEK_END);
        require(lseek(p.fd, 0, SEEK_SET) == 0 && size == p.length, "DMA allocation bounds");
    } else {
        struct stat st{};
        require(!fstat(p.fd, &st) && S_ISREG(st.st_mode) && st.st_size >= p.length, "short memfd");
    }
}
inline void cpu(const Plane &p, Bytes &out) {
    require(out.size() == p.packed(), "invalid destination");
    if (!p.dma) {
        for (unsigned y = 0; y < p.height; y++)
            require(pread(p.fd, out.data() + y * p.row(), p.row(), p.offset + y * p.pitch) ==
                        ssize_t(p.row()),
                    "short row");
        return;
    }
    auto addr = mmap(nullptr, p.length, PROT_READ, MAP_SHARED, p.fd, 0);
    require(addr != MAP_FAILED, "unmappable DMA");
    bool ok = sync_cpu(p.fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    if (ok) {
        for (unsigned y = 0; y < p.height; y++)
            std::memcpy(out.data() + y * p.row(), static_cast<uint8_t *>(addr) + p.offset + y * p.pitch,
                        p.row());
        ok = sync_cpu(p.fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
    }
    munmap(addr, p.length);
    require(ok, "DMA CPU synchronization failed");
}
} // namespace experiment
