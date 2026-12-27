#include "../../graphics/capture_x11.hpp"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <string_view>
#include <sys/resource.h>
#include <vector>

using namespace md::graphics;
using namespace md::graphics::x11;
using Clock = std::chrono::steady_clock;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "failed line %d: %s\n", __LINE__, #x); std::exit(1); } } while (0)

struct Fixture {
    static xcb_connection_t* connect() {
        auto c = xcb_connect(nullptr, nullptr);
        CHECK(c && !xcb_connection_has_error(c));
        return c;
    }
    xcb_connection_t* c = connect();
    xcb_screen_t* screen = xcb_setup_roots_iterator(xcb_get_setup(c)).data;
    xcb_window_t window = xcb_generate_id(c);
    xcb_gcontext_t pen = xcb_generate_id(c);
    int remaining = -1;
    Size size;

    static bool valid(void* p, xcb_connection_t*, xcb_window_t w) noexcept {
        auto& f = *static_cast<Fixture*>(p);
        return w == f.window && (f.remaining < 0 || f.remaining-- > 0);
    }

    WindowGrant grant() { return {window, this, valid}; }

    void sync(xcb_void_cookie_t cookie) {
        if (auto error = xcb_request_check(c, cookie)) {
            std::fprintf(stderr, "X11 request %u failed with error %u (%ux%u)\n",
                         error->major_code, error->error_code, size.width, size.height);
            std::free(error);
            std::exit(1);
        }
        CHECK(!xcb_connection_has_error(c));
    }

    void create(xcb_window_t w, uint32_t color) {
        sync(xcb_create_window_checked(c, XCB_COPY_FROM_PARENT, w, screen->root, 0, 0,
            size.width, size.height, 0, XCB_WINDOW_CLASS_INPUT_OUTPUT,
            screen->root_visual, XCB_CW_BACK_PIXEL, &color));
        sync(xcb_map_window_checked(c, w));
    }

    explicit Fixture(Size s) : size(s) {
        create(window, 0x142638);
        sync(xcb_create_gc_checked(c, pen, window, 0, nullptr));
    }

    void draw(uint32_t rgb, uint16_t w = 32, uint16_t h = 32) {
        xcb_change_gc(c, pen, XCB_GC_FOREGROUND, &rgb);
        xcb_rectangle_t rects[] = {{0, 0, w, h}, {int16_t(size.width-1), int16_t(size.height-1), 1, 1}};
        sync(xcb_poly_fill_rectangle_checked(c, window, pen, 2, rects));
    }

    ~Fixture() { xcb_disconnect(c); }
};

static uint32_t pixel(Sample s, size_t index) {
    auto p = s.bgra.subspan(index * 4, 4);
    CHECK(p[3] == 255);
    return (p[2] << 16) | (p[1] << 8) | p[0];
}

static void stale(WindowStream& stream) {
    for (bool force : {true, false}) {
        auto s = stream.read(force);
        CHECK(s.status == Observation::stale && s.changed.empty() && s.bgra.empty());
    }
}

static void boundaries() {
    Fixture f({65, 33});
    auto g = f.grant();
    g.valid = nullptr;
    CHECK(!open_window(g));
    g = f.grant();
    g.window = f.screen->root;
    g.valid = [](void*, xcb_connection_t*, xcb_window_t) noexcept { return true; };
    CHECK(!open_window(g));
    setenv("WAYLAND_DISPLAY", "test", 1);
    CHECK(!open_window(f.grant()));
    unsetenv("WAYLAND_DISPLAY");
    Fixture big({8193, 1});
    CHECK(!open_window(big.grant()));
    for (int test = 0; test < 4; ++test) {
        Fixture t({65, 33});
        auto stream = open_window(t.grant());
        CHECK(stream && stream->read(true).status == Observation::baseline);
        uint32_t width = 66;
        switch (test) {
        case 0: t.sync(xcb_configure_window_checked(t.c, t.window, XCB_CONFIG_WINDOW_WIDTH, &width)); break;
        case 1: t.sync(xcb_unmap_window_checked(t.c, t.window)); break;
        case 2:
            t.sync(xcb_destroy_window_checked(t.c, t.window));
            t.create(t.window, 0xdeadbe);
            break;
        case 3: t.remaining = 2; break; // Revoked at publication.
        }
        stale(*stream);
    }
}

static double us(Clock::time_point start) {
    return std::chrono::duration<double, std::micro>(Clock::now()-start).count();
}

static void run(Size size, int rounds, const char* mode, std::optional<VulkanTarget> target,
                Observation expected) {
    Fixture f(size);
    auto start = Clock::now();
    auto stream = open_window(f.grant(), target);
    CHECK(stream && stream->size().width == size.width && stream->size().height == size.height);
    const auto allocated = stream->vulkan_bytes();
    if (expected == Observation::vulkan && !allocated) {
        std::fprintf(stderr, "%s unavailable or incompatible\n", mode);
        std::exit(77);
    }
    const auto bytes = size.width * size.height * 4;
    CHECK(expected == Observation::vulkan ? allocated >= 2*bytes + size.tiles()*4 : !allocated);
    // Cover the entire window with a different client-visible color.
    f.create(xcb_generate_id(f.c), 0xff00ff);
    auto first = stream->read(false);
    CHECK(first.status == Observation::baseline && first.bgra.size() == bytes &&
          pixel(first, 0) == 0x142638 && first.changed.size() == size.tiles() &&
          std::all_of(first.changed.begin(), first.changed.end(), [](auto n){return n == 1;}));
    double setup = us(start);
    auto check = [&](Sample s, uint32_t color, bool changed, bool dense = false) {
        CHECK(s.status == expected && s.bgra.size() == bytes && s.changed.size() == size.tiles());
        CHECK(pixel(s, 0) == color && pixel(s, bytes/4-1) == color);
        CHECK(pixel(s, 32) == (dense ? color : 0x142638));
        for (size_t i = 0; i < size.tiles(); ++i)
            CHECK(s.changed[i] == unsigned(changed && (dense || !i || i+1 == size.tiles())));
        CHECK(stream->vulkan_bytes() == allocated);
    };
    f.draw(0x123456);
    check(stream->read(false), 0x123456, true);
    check(stream->read(true), 0x123456, false);
    auto cpu = std::clock();
    start = Clock::now();
    for (int i = 0; i < 100000; ++i) {
        auto s = stream->read(false);
        CHECK(s.status == Observation::idle && s.bgra.empty() && s.changed.empty());
    }
    double idle = us(start), idle_cpu = 1e6*(std::clock()-cpu)/CLOCKS_PER_SEC;
    std::vector<double> times, forced;
    for (int i = 1; i <= rounds; ++i) {
        auto color = 0x112233u + 0x010307u * i;
        start = Clock::now();
        f.draw(color);
        auto s = stream->read(false);
        check(s, color, true);
        times.push_back(us(start));
        start = Clock::now();
        check(stream->read(true), color, false);
        forced.push_back(us(start));
    }
    // Thirty observation opportunities between actions. Both arms must
    // verify the final pixels afresh even if no new damage arrived.
    auto workflow = [&](bool poll) {
        start = Clock::now();
        for (unsigned i = 1; i <= 20; ++i) {
            auto rgb = 0x224400u + i;
            f.draw(rgb);
            check(stream->read(true), rgb, true);
            for (int tick = 0; tick < 30; ++tick) {
                auto s = stream->read(poll);
                if (poll) check(s, rgb, false);
                else CHECK(s.status == Observation::idle && s.bgra.empty());
            }
            check(stream->read(true), rgb, false);
        }
        return us(start);
    };
    double polling, event;
    if (std::getenv("EVENT_FIRST")) {
        event = workflow(false);
        polling = workflow(true);
    } else {
        polling = workflow(true);
        event = workflow(false);
    }
    // A burst must yield the newest sequence and a full dense map.
    for (int i = 0; i < 16; ++i) f.draw(0x669900 + i, size.width, size.height);
    check(stream->read(false), 0x66990f, true, true);
    f.draw(0x123456);
    auto sample = stream->read(true);
    CHECK(sample.status == expected && pixel(sample, 0) == 0x123456 && pixel(sample, 32) == 0x66990f);
    if (size.width == 321) {
        // Paint a different RGB sequence on each bar for the capture proof.
        for (unsigned i = 0; i < 10; ++i) {
            uint32_t color = 0x123456 + i * 0x0c0810;
            xcb_change_gc(f.c, f.pen, XCB_GC_FOREGROUND, &color);
            auto height = uint16_t(12 + 13*i);
            xcb_rectangle_t bar{int16_t(32*i+4), int16_t(176-height), 24, height};
            f.sync(xcb_poly_fill_rectangle_checked(f.c, f.window, f.pen, 1, &bar));
        }
        sample = stream->read(true);
        CHECK(sample.status == expected);
        for (unsigned i = 0; i < 10; ++i)
            CHECK(pixel(sample, 175*size.width + 32*i + 4) == 0x123456 + i*0x0c0810);
        FILE* out = std::fopen("window.ppm", "wb");
        CHECK(out);
        std::fprintf(out, "P6\n%u %u\n255\n", size.width, size.height);
        for (unsigned i = 0; i < bytes/4; ++i) {
            auto rgb = pixel(sample, i);
            for (int shift : {16, 8, 0}) std::fputc((rgb >> shift) & 255, out);
        }
        CHECK(!std::fclose(out));
    }
    std::sort(times.begin(), times.end());
    std::sort(forced.begin(), forced.end());
    rusage usage{};
    CHECK(!getrusage(RUSAGE_SELF, &usage));
    std::printf("%s,%u,%u,%d,%zu,%ld,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n",
        mode, size.width, size.height, rounds, allocated, usage.ru_maxrss, setup,
        idle, idle_cpu, times[(rounds-1)/2], times[(95*rounds-1)/100],
        forced[(rounds-1)/2], forced[(95*rounds-1)/100], polling, event);
}

// Independently vary which tile changes each round. A comparison against
// a frame two steps back would report the wrong map.
static void rotation(VulkanTarget target) {
    const Size size{97, 65};
    auto gpu = make_vulkan_stream(size, target);
    CHECK(gpu);
    std::vector<uint8_t> a(size.width * size.height * 4);
    auto b = a;
    std::vector<uint32_t> out(size.tiles()+1, 7), oracle = out;
    CHECK(!gpu->advance(b, out) && out == oracle);
    CHECK(gpu->upload(a, b));
    for (unsigned i = 0; i < 256; ++i) {
        auto x = (i * 37) % size.width;
        auto y = (i * 13) % size.height;
        b[(y*size.width + x)*4 + i%4] ^= 255;
        CHECK(!gpu->advance({}, out) && !gpu->advance(b, Map(out).first(size.tiles()-1)));
        CHECK(compare(size, {a, size.width*4}, {b, size.width*4}, oracle) == Result::cpu);
        CHECK(gpu->advance(b, out) && out == oracle && out.back() == 7);
        a = b;
    }
}

static void routed(std::optional<VulkanTarget> target, bool available) {
    using routing::State;
    Fixture f({65, 33});
    auto stream = routing::open_x11(f.grant(), target);
    CHECK(stream);
    std::vector<uint32_t> map(7, 8);
    auto first = stream->read({}, map);
    CHECK(first.state == State::initial && first.stamp == 1 && map.front() == 8);
    bool accelerated = false, host = false;
    for (unsigned i = 1; i <= 132; ++i) {
        // Alternating duplicate and changed frames expose stale rolling slots.
        bool changed = i % 2;
        if (changed) f.draw(0x133700 + i);
        auto r = stream->read({i}, map);
        CHECK(r.state == State::compared && r.stamp == i + 1 && map.back() == 8);
        for (unsigned j = 0; j < 6; ++j)
            CHECK(map[j] == unsigned(changed && (j == 0 || j == 5)));
        accelerated |= r.path == Result::accelerated;
        host |= r.path == Result::cpu || r.path == Result::fallback;
    }
    CHECK(host && accelerated == available);
    std::fill(map.begin(), map.end(), 8);
    f.remaining = 2;
    CHECK(stream->read({}, map).state == State::stale && map.front() == 8);
    f.remaining = -1;
    CHECK(stream->read({}, map).state == State::stale);
    stream.reset();
    auto fresh = routing::open_x11(f.grant(), std::nullopt);
    CHECK(fresh && fresh->read({}, map).state == State::initial);
    uint32_t width = 66;
    f.sync(xcb_configure_window_checked(f.c, f.window, XCB_CONFIG_WINDOW_WIDTH, &width));
    CHECK(fresh->read({}, map).state == State::stale && map.front() == 8);
}

int main(int argc, char** argv) {
    CHECK(argc == 2);
    std::string_view mode(argv[1]);
    if (mode == "fault") {
        Fixture f({65, 33});
        auto stream = open_window(f.grant(), VulkanTarget::hardware);
        CHECK(stream && stream->vulkan_bytes() == 1);
        CHECK(stream->read(true).status == Observation::baseline);
        f.draw(0x123456);
        CHECK(stream->read(true).status == Observation::vulkan);
        for (unsigned color : {0x345678, 0xabcdee}) {
            f.draw(color);
            auto s = stream->read(true);
            CHECK(s.status == Observation::fallback && !stream->vulkan_bytes());
            CHECK(pixel(s, 0) == color && s.changed.size() == 6);
            for (size_t i = 0; i < 6; ++i)
                CHECK(s.changed[i] == unsigned(i == 0 || i == 5));
        }
        return 0;
    }
    if (mode == "reject16") {
        Fixture f({65, 33});
        CHECK(f.screen->root_depth == 16 && !open_window(f.grant()));
        return 0;
    }
    boundaries();
    std::optional<VulkanTarget> target;
    Observation expected = Observation::vulkan;
    if (mode == "cpu") expected = Observation::cpu;
    else if (mode == "software") target = VulkanTarget::software;
    else if (mode == "intel") target = VulkanTarget::intel;
    else if (mode == "nvidia") target = VulkanTarget::nvidia;
    else if (mode == "fallback") {
        target = VulkanTarget::hardware;
        expected = Observation::fallback;
    } else return 2;
    routed(target, expected == Observation::vulkan);
    run({321, 193}, 200, argv[1], target, expected);
    run({1920, 1080}, 40, argv[1], target, expected);
    if (expected == Observation::vulkan) rotation(*target);
}
