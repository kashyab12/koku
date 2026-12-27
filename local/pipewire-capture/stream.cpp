#include "ingest.hpp"
#include <pipewire/pipewire.h>
#include <spa/param/video/format-utils.h>
#include <linux/dma-heap.h>
#include <fcntl.h>
#include <cstdio>

#include "vulkan.hpp"

using namespace experiment;
constexpr unsigned W = 127, H = 63, P = 544, Off = 16, N = 65536;
struct Run;
struct End {
    Run *run;
    bool source;
    pw_stream *stream{};
    spa_hook hook{};
    spa_video_info_raw format{};
    bool ready{};
};
struct Run {
    pw_main_loop *loop;
    bool dma;
    End source{this, true}, sink{this, false};
    uint32_t input{}, output{};
    pw_proxy *link{};
    unsigned produced{}, last{}, seen{}, gpu{};
    Vulkan vk;
    bool failed{};
    void fail(const char *why) {
        fprintf(stderr, "failed: %s\n", why);
        failed = true;
        pw_main_loop_quit(loop);
    }
};
void core_error(void *data, uint32_t, int, int, const char *msg) { static_cast<Run *>(data)->fail(msg); }
void state(void *data, pw_stream_state, pw_stream_state s, const char *err) {
    auto &e = *static_cast<End *>(data);
    auto &r = *e.run;
    if (s == PW_STREAM_STATE_ERROR) {
        r.fail(err);
        return;
    }
}
void global(void *data, uint32_t id, uint32_t, const char *type, uint32_t, const spa_dict *props_) {
    auto &r = *static_cast<Run *>(data);
    if (strcmp(type, PW_TYPE_INTERFACE_Port) || r.link)
        return;
    auto node = spa_dict_lookup(props_, PW_KEY_NODE_ID);
    if (!node)
        return;
    if (atoi(node) == int(pw_stream_get_node_id(r.source.stream)))
        r.output = id;
    if (atoi(node) == int(pw_stream_get_node_id(r.sink.stream)))
        r.input = id;
    if (!r.input || !r.output)
        return;
    auto out = pw_stream_get_node_id(r.source.stream), in = pw_stream_get_node_id(r.sink.stream);
    auto props = pw_properties_new(nullptr, nullptr);
    if (!props) {
        r.fail("link properties");
        return;
    }
    pw_properties_setf(props, PW_KEY_LINK_INPUT_PORT, "%u", r.input);
    pw_properties_setf(props, PW_KEY_LINK_OUTPUT_PORT, "%u", r.output);
    pw_properties_setf(props, PW_KEY_LINK_OUTPUT_NODE, "%u", out);
    pw_properties_setf(props, PW_KEY_LINK_INPUT_NODE, "%u", in);
    r.link = static_cast<pw_proxy *>(pw_core_create_object(pw_stream_get_core(r.source.stream),
                                                           "link-factory", PW_TYPE_INTERFACE_Link,
                                                           PW_VERSION_LINK, &props->dict, 0));
    pw_properties_free(props);
    if (!r.link)
        r.fail("link");
}
void format_changed(void *data, uint32_t id, const spa_pod *param) {
    if (id != SPA_PARAM_Format)
        return;
    auto &e = *static_cast<End *>(data);
    e.ready = false;
    if (!param)
        return;
    auto dma = e.run->dma;
    e.format = {};
    if (spa_format_video_raw_parse(param, &e.format) < 0 || e.format.size.width != W ||
        e.format.size.height != H || e.format.format != SPA_VIDEO_FORMAT_BGRA ||
        e.format.flags != (dma ? SPA_VIDEO_FLAG_MODIFIER : 0) || e.format.modifier != 0) {
        e.run->fail("negotiation");
        return;
    }
    uint8_t buf[512];
    spa_pod_builder b = SPA_POD_BUILDER_INIT(buf, sizeof buf);
    auto p = static_cast<const spa_pod *>(spa_pod_builder_add_object(
        &b, SPA_TYPE_OBJECT_ParamBuffers, SPA_PARAM_Buffers, SPA_PARAM_BUFFERS_buffers, SPA_POD_Int(4),
        SPA_PARAM_BUFFERS_blocks, SPA_POD_Int(1), SPA_PARAM_BUFFERS_size, SPA_POD_Int(N),
        SPA_PARAM_BUFFERS_stride, SPA_POD_Int(P), SPA_PARAM_BUFFERS_dataType,
        SPA_POD_CHOICE_FLAGS_Int(1 << (dma ? SPA_DATA_DmaBuf : SPA_DATA_MemFd))));
    if (pw_stream_update_params(e.stream, &p, 1) < 0)
        e.run->fail("buffers");
    else
        e.ready = true;
}
void add(void *data, pw_buffer *b) {
    auto &e = *static_cast<End *>(data);
    if (!e.source)
        return;
    if (!b->buffer || b->buffer->n_datas != 1 || !b->buffer->datas) {
        e.run->fail("allocation layout");
        return;
    }
    auto &d = b->buffer->datas[0];
    if (!(d.type & (1u << (e.run->dma ? SPA_DATA_DmaBuf : SPA_DATA_MemFd)))) {
        e.run->fail("allocation type");
        return;
    }
    int fd = -1;
    if (e.run->dma) {
        // Only the generated producer creates DMA storage. No external nodes are accepted.
        int heap = open("/dev/dma_heap/system", O_RDWR | O_CLOEXEC);
        dma_heap_allocation_data a{};
        a.len = N;
        a.fd_flags = O_RDWR | O_CLOEXEC;
        if (heap >= 0) {
            if (!ioctl(heap, DMA_HEAP_IOCTL_ALLOC, &a))
                fd = a.fd;
            close(heap);
        }
    } else {
        fd = memfd_create("generated", MFD_CLOEXEC);
        if (fd >= 0 && ftruncate(fd, N)) {
            close(fd);
            fd = -1;
        }
    }
    if (fd < 0) {
        e.run->fail("fixture allocation");
        return;
    }
    d.type = e.run->dma ? SPA_DATA_DmaBuf : SPA_DATA_MemFd;
    d.flags = SPA_DATA_FLAG_READWRITE;
    d.fd = fd;
    d.maxsize = N;
    d.mapoffset = 0;
    b->user_data = reinterpret_cast<void *>(intptr_t(fd) + 1);
}
void remove_buffer(void *data, pw_buffer *b) {
    if (static_cast<End *>(data)->source && b->user_data)
        close(int(intptr_t(b->user_data) - 1));
}
void generate(Run &r, spa_buffer &b) {
    require(b.n_datas == 1 && b.datas && b.datas->chunk && b.datas->maxsize == N, "producer buffer");
    auto &d = b.datas[0];
    require(r.produced < 255, "sequence exhausted");
    auto map = static_cast<uint8_t *>(mmap(nullptr, N, PROT_READ | PROT_WRITE, MAP_SHARED, d.fd, 0));
    require(map != MAP_FAILED, "producer map");
    bool ok = !r.dma || sync_cpu(d.fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
    if (ok) {
        memset(map, 0xaa, N);
        auto k = ++r.produced;
        for (unsigned y = 0; y < H; y++) {
            auto row = map + Off + y * P;
            for (unsigned x = 0; x < W; x++) {
                *row++ = k;
                *row++ = x;
                *row++ = y;
                *row++ = 255;
            }
        }
        ok = !r.dma || sync_cpu(d.fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);
    }
    munmap(map, N);
    require(ok, "producer sync");
    *d.chunk = {Off, H * P, P, 0};
}
void consume(Run &r, spa_buffer &b) {
    auto [f, used_vulkan] = ingest(r.vk, r.sink.format, b);
    if (used_vulkan)
        ++r.gpu;
    f.sequence = f.bgra.front();
    require(f.sequence > r.last && f.sequence <= r.produced, "stale sequence");
    for (unsigned y = 0; y < H; y++)
        for (unsigned x = 0; x < W; x++) {
            auto v = f.bgra.data() + y * f.stride + 4 * x;
            require(v[0] == f.sequence && v[1] == x && v[2] == y && v[3] == 255, "pixel mismatch");
        }
    r.last = f.sequence;
    if (++r.seen == 16)
        pw_main_loop_quit(r.loop);
}
void process(void *data) {
    auto &e = *static_cast<End *>(data);
    auto &r = *e.run;
    if (r.failed)
        return;
    auto b = pw_stream_dequeue_buffer(e.stream);
    if (!b)
        return;
    try {
        require(e.ready, "no format");
        if (e.source)
            generate(r, *b->buffer);
        else
            consume(r, *b->buffer);
        if (pw_stream_queue_buffer(e.stream, b) < 0)
            r.fail("queue");
    } catch (const std::exception &ex) {
        r.fail(ex.what());
    }
}
const pw_stream_events events{.version = PW_VERSION_STREAM_EVENTS,
                              .state_changed = state,
                              .param_changed = format_changed,
                              .add_buffer = add,
                              .remove_buffer = remove_buffer,
                              .process = process};
void start(End &e, pw_core *core) {
    e.stream = pw_stream_new(core, e.source ? "generated" : "verify",
                             pw_properties_new(PW_KEY_MEDIA_TYPE, "Video", "adapter.auto-port-config",
                                               "{ mode = passthrough }", PW_KEY_NODE_WANT_DRIVER, "true",
                                               nullptr));
    require(e.stream, "stream");
    pw_stream_add_listener(e.stream, &e.hook, &events, &e);
    uint8_t buf[512];
    spa_pod_builder builder = SPA_POD_BUILDER_INIT(buf, sizeof buf);
    spa_video_info_raw fmt{};
    fmt.format = SPA_VIDEO_FORMAT_BGRA;
    fmt.size = {W, H};
    fmt.framerate = {30, 1};
    if (e.run->dma)
        fmt.flags = SPA_VIDEO_FLAG_MODIFIER;
    const spa_pod *p = spa_format_video_raw_build(&builder, SPA_PARAM_EnumFormat, &fmt);
    require(pw_stream_connect(e.stream, e.source ? PW_DIRECTION_OUTPUT : PW_DIRECTION_INPUT, PW_ID_ANY,
                              e.source ? PW_STREAM_FLAG_ALLOC_BUFFERS : PW_STREAM_FLAG_NONE, &p, 1) >= 0,
            "connect");
}
int main(int argc, char **argv) try {
    bool dma = argc == 2 && !strcmp(argv[1], "--dma");
    require(argc == 1 || dma, "usage: stream [--dma]");
    if (dma && access("/dev/dma_heap/system", R_OK | W_OK)) {
        puts("SKIP no system DMA heap");
        return 77;
    }
    pw_init(nullptr, nullptr);
    Run r{pw_main_loop_new(nullptr), dma};
    require(r.loop, "main loop");
    auto ctx = pw_context_new(pw_main_loop_get_loop(r.loop),
                              pw_properties_new(PW_KEY_CONFIG_NAME, "private.conf", nullptr), 0);
    require(ctx, "context");
    auto core = pw_context_connect_self(ctx, nullptr, 0);
    require(core, "private core");
    const pw_core_events core_events{.version = PW_VERSION_CORE_EVENTS, .error = core_error};
    spa_hook core_hook{};
    pw_core_add_listener(core, &core_hook, &core_events, &r);
    start(r.source, core);
    start(r.sink, core);
    auto reg = pw_core_get_registry(core, PW_VERSION_REGISTRY, 0);
    require(reg, "registry");
    spa_hook hook{};
    const pw_registry_events callbacks{.version = PW_VERSION_REGISTRY_EVENTS, .global = global};
    pw_registry_add_listener(reg, &hook, &callbacks, &r);
    pw_main_loop_run(r.loop);
    pw_proxy_destroy(reinterpret_cast<pw_proxy *>(reg));
    if (r.link)
        pw_proxy_destroy(r.link);
    pw_stream_destroy(r.sink.stream);
    pw_stream_destroy(r.source.stream);
    spa_hook_remove(&core_hook);
    pw_core_disconnect(core);
    pw_context_destroy(ctx);
    pw_main_loop_destroy(r.loop);
    pw_deinit();
    printf("storage=%s produced=%u verified=%u Vulkan=%u CPU=%u\n", dma ? "DMA" : "MemFd", r.produced,
           r.seen, r.gpu, r.seen - r.gpu);
    return r.failed || r.seen != 16;
} catch (const std::exception &ex) {
    fprintf(stderr, "%s\n", ex.what());
    return 1;
}
