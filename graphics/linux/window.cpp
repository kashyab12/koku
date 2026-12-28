#include "../capture_x11.hpp"

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <xcb/composite.h>
#include <xcb/damage.h>

namespace md::graphics::x11 {
namespace {
template<class T> auto own(T* p) {
    return std::unique_ptr<T, decltype(&std::free)>(p, std::free);
}

bool packed(const xcb_setup_t* setup, xcb_window_t root, uint8_t depth, xcb_visualid_t visual) {
    if (setup->image_byte_order != XCB_IMAGE_ORDER_LSB_FIRST ||
        (depth != 24 && depth != 32)) return false;
    auto f = xcb_setup_pixmap_formats_iterator(setup);
    while (f.rem && f.data->depth != depth) xcb_format_next(&f);
    if (!f.rem || f.data->bits_per_pixel != 32) return false;
    for (auto s = xcb_setup_roots_iterator(setup); s.rem; xcb_screen_next(&s)) {
        if (s.data->root != root) continue;
        for (auto d = xcb_screen_allowed_depths_iterator(s.data); d.rem; xcb_depth_next(&d)) {
            if (d.data->depth != depth) continue;
            for (auto v = xcb_depth_visuals_iterator(d.data); v.rem; xcb_visualtype_next(&v)) {
                if (v.data->visual_id == visual)
                    return v.data->_class == XCB_VISUAL_CLASS_TRUE_COLOR &&
                           v.data->red_mask == 0xff0000 && v.data->green_mask == 0xff00 &&
                           v.data->blue_mask == 0xff;
            }
        }
    }
    return false;
}

class Capture final : public WindowStream {
    WindowGrant grant;
    xcb_connection_t* c = xcb_connect(nullptr, nullptr);
    xcb_pixmap_t pix{};
    xcb_damage_damage_t damage{};
    uint8_t notify{}, depth{};
    Size extent{};
    bool dirty = true, dead = false, requested = false, seeded = false;
    std::vector<uint32_t> map;
    std::unique_ptr<VulkanStream> gpu;
    std::optional<routing::Router> router;
    decltype(own(static_cast<xcb_get_image_reply_t*>(nullptr))) previous{nullptr, std::free};

    bool checked(xcb_void_cookie_t cookie) {
        return !own(xcb_request_check(c, cookie)) && !xcb_connection_has_error(c);
    }

    bool events() {
        // This private link subscribes only to damage and structure.
        // Retire on any other event, protocol error or event flood.
        for (int i = 0; i < 256; ++i) {
            auto event = own(xcb_poll_for_event(c));
            if (!event) return !xcb_connection_has_error(c);
            if (event->response_type != notify) return false;
            dirty = true;
        }
        return false;
    }

    bool valid() {
        return grant.valid(grant.context, c, grant.window) && events();
    }

    Sample stale() {
        dead = true;
        previous.reset();
        gpu.reset();
        return {Observation::stale};
    }

    Observation diff(std::span<const uint8_t> a, std::span<const uint8_t> b) {
        auto accelerate = [&] {
            if (seeded ? gpu->advance(b, map) : (gpu->upload(a, b) && gpu->resident(map))) {
                seeded = true;
                return Result::accelerated;
            }
            gpu.reset();
            return Result::invalid;
        };
        auto cpu = [&] {
            seeded = false; // a later GPU comparison needs both current originals
            unsigned stride = extent.width * 4;
            return compare(extent, {a, stride}, {b, stride}, map);
        };
        if (router) {
            auto bytes = b.size() * (seeded ? 1 : 2) + map.size() * 4;
            auto path = router->compare({routing::Storage::host, 0, bytes}, map,
                                        bool(gpu), cpu, accelerate);
            if (path == Result::invalid) return Observation::stale;
            if (path == Result::accelerated) return Observation::vulkan;
            return requested && !gpu ? Observation::fallback : Observation::cpu;
        }
        if (gpu && accelerate() == Result::accelerated) return Observation::vulkan;
        if (cpu() != Result::cpu) return Observation::stale;
        return requested ? Observation::fallback : Observation::cpu;
    }

public:
    explicit Capture(WindowGrant g) : grant(g) {}
    ~Capture() override { xcb_disconnect(c); }
    Size size() const noexcept override { return extent; }
    std::size_t vulkan_bytes() const noexcept override { return gpu ? gpu->buffer_bytes() : 0; }

    bool bind(std::optional<VulkanTarget> target, bool adaptive) {
        if (xcb_connection_has_error(c)) return false;
        auto w = grant.window;
        auto setup = xcb_get_setup(c);
        for (auto s = xcb_setup_roots_iterator(setup); s.rem; xcb_screen_next(&s))
            if (w == s.data->root) return false;
        auto composite = own(xcb_composite_query_version_reply(
            c, xcb_composite_query_version(c, 0, 4), nullptr));
        auto version = own(xcb_damage_query_version_reply(
            c, xcb_damage_query_version(c, 1, 1), nullptr));
        if (!composite || (!composite->major_version && composite->minor_version < 2) ||
            !version || version->major_version != 1) return false;
        notify = xcb_get_extension_data(c, &xcb_damage_id)->first_event + XCB_DAMAGE_NOTIFY;
        uint32_t mask = XCB_EVENT_MASK_STRUCTURE_NOTIFY;
        if (!checked(xcb_change_window_attributes_checked(c, w, XCB_CW_EVENT_MASK, &mask)) ||
            !valid()) return false;
        auto a = own(xcb_get_window_attributes_reply(c, xcb_get_window_attributes(c, w), nullptr));
        auto g = own(xcb_get_geometry_reply(c, xcb_get_geometry(c, w), nullptr));
        if (!a || a->map_state != XCB_MAP_STATE_VIEWABLE || a->override_redirect ||
            !g || g->border_width || !packed(setup, g->root, g->depth, a->visual)) return false;
        depth = g->depth;
        extent = {g->width, g->height};
        if (!extent.tiles() || !valid()) return false;
        pix = xcb_generate_id(c);
        damage = xcb_generate_id(c);
        if (!checked(xcb_composite_redirect_window_checked(c, w, XCB_COMPOSITE_REDIRECT_AUTOMATIC)) ||
            !checked(xcb_composite_name_window_pixmap_checked(c, w, pix)) ||
            !checked(xcb_damage_create_checked(c, damage, w, XCB_DAMAGE_REPORT_LEVEL_NON_EMPTY)) ||
            !valid()) return false;
        map.resize(extent.tiles(), 1);
        if (adaptive) router.emplace(extent);
        requested = target.has_value();
        if (target) gpu = make_vulkan_stream(extent, *target);
        return valid();
    }

    Sample read(bool force) noexcept override {
        if (dead || !events()) return stale();
        if (!force && !dirty) return {Observation::idle};
        if (!valid()) return stale();
        // Clear before reading so damage racing the snapshot remains pending.
        dirty = false;
        xcb_damage_subtract(c, damage, XCB_NONE, XCB_NONE);
        auto image = own(xcb_get_image_reply(c, xcb_get_image(c, XCB_IMAGE_FORMAT_Z_PIXMAP,
            pix, 0, 0, extent.width, extent.height, UINT32_MAX), nullptr));
        int length = extent.width * extent.height * 4;
        if (!image || image->depth != depth || xcb_get_image_data_length(image.get()) != length ||
            !valid()) return stale();
        auto pixels = std::span(xcb_get_image_data(image.get()), std::size_t(length));
        if (depth == 24)
            for (int i = 3; i < length; i += 4) pixels[i] = 255;
        auto result = previous ? diff({xcb_get_image_data(previous.get()), pixels.size()}, pixels)
                               : Observation::baseline;
        if (result == Observation::stale || !valid()) return stale();
        previous = std::move(image);
        return {result, pixels, map};
    }
};
} // namespace

static std::unique_ptr<WindowStream> start(WindowGrant grant, std::optional<VulkanTarget> target,
                                           bool adaptive) {
    const char* session = std::getenv("XDG_SESSION_TYPE");
    if (!grant.window || !grant.valid || !std::getenv("DISPLAY") ||
        std::getenv("WAYLAND_DISPLAY") || std::getenv("WAYLAND_SOCKET") ||
        (session && std::strcmp(session, "x11"))) return {};
    auto stream = std::make_unique<Capture>(grant);
    if (!stream->bind(target, adaptive)) return {};
    return stream;
}

std::unique_ptr<WindowStream> open_window(WindowGrant grant) {
    return start(grant, VulkanTarget::hardware, true);
}

std::unique_ptr<WindowStream> open_window(WindowGrant grant, std::optional<VulkanTarget> target) {
    return start(grant, target, false);
}
} // namespace md::graphics::x11

namespace md::graphics::routing {
std::unique_ptr<Stream> open_x11(x11::WindowGrant grant, std::optional<VulkanTarget> target) {
    auto stream = x11::start(grant, target, true);
    if (!stream) return {};
    auto size = stream->size();
    return wrap(size, [s = std::move(stream), stamp = uint64_t{}](
        Request req, Map out, std::stop_token) mutable -> Reading {
        if (req.sequence || req.wait.count() || req.after > stamp) return {State::invalid};
        auto sample = s->read(true);
        using enum x11::Observation;
        if (sample.status == stale) return {State::stale};
        if (sample.status == idle) return {State::pending};
        if (sample.status == baseline) return {State::initial, Result::invalid, ++stamp};
        std::copy(sample.changed.begin(), sample.changed.end(), out.begin());
        return {State::compared, sample.status == vulkan ? Result::accelerated :
                sample.status == fallback ? Result::fallback : Result::cpu, ++stamp};
    });
}
} // namespace md::graphics::routing
