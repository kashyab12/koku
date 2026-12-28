// Run only on a disposable Xvfb display. The fake fails after touching the map.
#include "capture_x11.hpp"
#include <array>
#include <cassert>
#include <cstdlib>

using namespace md::graphics;
using namespace md::graphics::x11;

#ifndef REAL_VULKAN
static unsigned attempts, dispatches;
static bool available;
struct Fault final : VulkanStream {
    explicit Fault(Size s) : VulkanStream(s) {}
    size_t buffer_bytes() const noexcept override { return 1; }
    bool upload(std::span<const uint8_t>, std::span<const uint8_t>) noexcept override { return true; }
    bool resident(Map out) noexcept override {
        ++dispatches;
        out.front() = 99;
        return false;
    }
    bool advance(std::span<const uint8_t>, Map) noexcept override { std::abort(); }
};

std::unique_ptr<VulkanStream> md::graphics::make_vulkan_stream(Size s, VulkanTarget t) noexcept {
    assert(t == VulkanTarget::hardware);
    ++attempts;
    return available ? std::make_unique<Fault>(s) : nullptr;
}
#endif

int main() {
    auto c = xcb_connect(nullptr, nullptr);
    assert(c && !xcb_connection_has_error(c));
    auto root = xcb_setup_roots_iterator(xcb_get_setup(c)).data;
    auto w = xcb_generate_id(c);
    auto check = [&](xcb_void_cookie_t op) { assert(!xcb_request_check(c, op)); };
    uint32_t color = 0;
    check(xcb_create_window_checked(c, XCB_COPY_FROM_PARENT, w, root->root, 0, 0, 33, 33, 0,
        XCB_WINDOW_CLASS_INPUT_OUTPUT, root->root_visual, XCB_CW_BACK_PIXEL, &color));
    check(xcb_map_window_checked(c, w));
    WindowGrant grant{w, &w, [](void* p, xcb_connection_t*, xcb_window_t id) noexcept {
        return *static_cast<xcb_window_t*>(p) == id;
    }};
    {
        auto cpu = open_window(grant, std::nullopt);
        assert(cpu && cpu->read(true).status == Observation::baseline);
        assert(cpu->read(true).status == Observation::cpu);
    }
    {
        auto native = open_window(grant);
        assert(native && native->read(true).status == Observation::baseline);
        assert(native->read(true).status == Observation::fallback);
#ifndef REAL_VULKAN
        assert(attempts == 1);
        available = true;
#endif
    }
#ifndef REAL_VULKAN
    {
        auto native = open_window(grant);
        assert(native && native->read(true).status == Observation::baseline);
        assert(native->read(true).status == Observation::cpu);
        assert(native->read(true).status == Observation::fallback && dispatches == 1);
    }
#endif
    using routing::State;
    auto stream = routing::open_x11(grant);
    std::array<uint32_t, 5> out{7,7,7,7,7};
    assert(stream && stream->read({}, out).state == State::initial && out.front() == 7);
    for (unsigned i = 1; i <= 4; ++i) {
        check(xcb_change_window_attributes_checked(c, w, XCB_CW_BACK_PIXEL, &i));
        check(xcb_clear_area_checked(c, false, w, 32, 32, 1, 1));
        auto r = stream->read({i}, out);
        assert(r.state == State::compared && r.stamp == i + 1);
#ifndef REAL_VULKAN
        assert(r.path == (i == 1 ? Result::cpu : Result::fallback));
#else
        assert(r.path == Result::fallback);
#endif
        assert((out == std::array<uint32_t, 5>{0,0,0,1,7}));
    }
#ifndef REAL_VULKAN
    assert(attempts == 3 && dispatches == 2);
#endif
    w = 0;
    out.fill(8);
    assert(stream->read({}, out).state == State::stale && out.front() == 8);
    stream.reset();
    xcb_disconnect(c);
}
