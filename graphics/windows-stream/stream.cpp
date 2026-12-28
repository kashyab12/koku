#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include "../capture_windows.hpp"
#include <optional>
#include "../vulkan/surface.hpp"
#include <windows.h>
#include <d3d11.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <algorithm>
#include <vector>

namespace md::graphics::windows {
namespace {
using namespace winrt::Windows::Graphics::Capture;
using namespace winrt::Windows::Graphics::DirectX;
using winrt::check_hresult;
using winrt::com_ptr;
using Texture = com_ptr<ID3D11Texture2D>;

class Capture final : public Stream {
    HWND hwnd{};
    com_ptr<IDXGISwapChain> chain;
    com_ptr<ID3D11Device> device;
    com_ptr<ID3D11DeviceContext> ctx;
    Direct3D11CaptureFramePool pool{nullptr};
    GraphicsCaptureSession session{nullptr};
    GraphicsCaptureItem item{nullptr};
    Size full{}, region{};
    D3D11_BOX crop{};
    Texture stamps, images[2], reads[2];
    std::unique_ptr<VulkanSurface> gpu;
    std::vector<uint32_t> map;
    unsigned slot{}, last{};
    bool lost{}, staged{};
    std::optional<routing::Router> router;
    Result path = Result::invalid;
    static constexpr wchar_t property[] = L"md.windows.stream.973e3b14";

    bool valid() const noexcept {
        RECT r{};
        return GetWindowThreadProcessId(hwnd, nullptr) == GetCurrentThreadId() &&
               GetPropW(hwnd, property) == this && IsWindowVisible(hwnd) && !IsIconic(hwnd) &&
               GetClientRect(hwnd, &r) && unsigned(r.right) == full.width &&
               unsigned(r.bottom) == full.height && SUCCEEDED(device->GetDeviceRemovedReason());
    }

    Status retire() noexcept {
        lost = true;
        return Status::lost;
    }

    Texture make(Size s, bool read) {
        D3D11_TEXTURE2D_DESC d{};
        d.Width = s.width;
        d.Height = s.height;
        d.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
        d.ArraySize = d.MipLevels = d.SampleDesc.Count = 1;
        d.Usage = read ? D3D11_USAGE_STAGING : D3D11_USAGE_DEFAULT;
        if (read)
            d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        Texture result;
        check_hresult(device->CreateTexture2D(&d, nullptr, result.put()));
        return result;
    }

    bool matches(ID3D11Texture2D *src, unsigned expected) {
        for (unsigned i = 0; i < 2; ++i) {
            unsigned x = i ? full.width - 1 : 0, y = i ? full.height - 1 : 0;
            D3D11_BOX pixel{x, y, 0, x + 1, y + 1, 1};
            ctx->CopySubresourceRegion(stamps.get(), 0, i, 0, 0, src, 0, &pixel);
        }
        D3D11_MAPPED_SUBRESOURCE m{};
        check_hresult(ctx->Map(stamps.get(), 0, D3D11_MAP_READ, 0, &m));
        auto pixels = static_cast<const uint32_t *>(m.pData);
        bool ok = (pixels[0] & 0xffffff) == expected && (pixels[1] & 0xffffff) == (expected ^ 0xffffff);
        ctx->Unmap(stamps.get(), 0);
        return ok;
    }

    void cpu() {
        if (!reads[0]) {
            for (auto &read : reads)
                read = make(region, true);
        }
        if (last && !staged)
            ctx->CopyResource(reads[slot ^ 1].get(), images[slot ^ 1].get());
        ctx->CopyResource(reads[slot].get(), images[slot].get());
        Frame f[2]{};
        unsigned count = last ? 2 : 1;
        for (unsigned i = 0; i < count; ++i) {
            D3D11_MAPPED_SUBRESOURCE m{};
            auto hr = ctx->Map(reads[slot ^ i].get(), 0, D3D11_MAP_READ, 0, &m);
            if (FAILED(hr)) {
                if (i)
                    ctx->Unmap(reads[slot].get(), 0);
                check_hresult(hr);
            }
            f[i] = {{static_cast<const uint8_t *>(m.pData), size_t(m.RowPitch) * region.height},
                    m.RowPitch};
        }
        auto result = compare(region, f[0], f[count - 1], map);
        for (unsigned i = 0; i < count; ++i)
            ctx->Unmap(reads[slot ^ i].get(), 0);
        if (result != Result::cpu)
            check_hresult(E_FAIL);
    }

  public:
    ~Capture() override {
        if (session)
            try {
                session.Close();
            } catch (...) {
            }
        if (pool)
            try {
                pool.Close();
            } catch (...) {
            }
        if (hwnd && GetPropW(hwnd, property) == this)
            RemovePropW(hwnd, property);
    }

    bool init(IDXGISwapChain *sc, Source source, unsigned x, unsigned y, Size request, bool accel) {
        if (!sc)
            return false;
        DXGI_SWAP_CHAIN_DESC desc{};
        check_hresult(sc->GetDesc(&desc));
        hwnd = desc.OutputWindow;
        full = {desc.BufferDesc.Width, desc.BufferDesc.Height};
        if (!desc.Windowed || desc.SampleDesc.Count != 1 ||
            desc.BufferDesc.Format != DXGI_FORMAT_B8G8R8A8_UNORM || !full.tiles() || full.width < 2 ||
            x >= full.width || y >= full.height ||
            GetWindowThreadProcessId(hwnd, nullptr) != GetCurrentThreadId() ||
            GetPropW(hwnd, property) || !SetPropW(hwnd, property, this))
            return false;
        region = {std::min(request.width, full.width - x), std::min(request.height, full.height - y)};
        if (!region.tiles())
            return false;
        crop = {x, y, 0, x + region.width, y + region.height, 1};
        chain.copy_from(sc);
        check_hresult(sc->GetDevice(__uuidof(ID3D11Device), device.put_void()));
        device->GetImmediateContext(ctx.put());
        if (!valid())
            return false;
        if (source == Source::compositor) {
            if (!GraphicsCaptureSession::IsSupported())
                return false;
            auto factory =
                winrt::get_activation_factory<GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
            check_hresult(factory->CreateForWindow(hwnd, winrt::guid_of<GraphicsCaptureItem>(),
                                                   winrt::put_abi(item)));
            auto s = item.Size();
            if (unsigned(s.Width) != full.width || unsigned(s.Height) != full.height)
                return false;
            com_ptr<IInspectable> wrapper;
            check_hresult(
                CreateDirect3D11DeviceFromDXGIDevice(device.as<IDXGIDevice>().get(), wrapper.put()));
            pool = Direct3D11CaptureFramePool::CreateFreeThreaded(
                wrapper.as<Direct3D11::IDirect3DDevice>(), DirectXPixelFormat::B8G8R8A8UIntNormalized,
                2, s);
            session = pool.CreateCaptureSession(item);
            session.IsCursorCaptureEnabled(false);
            session.StartCapture();
        } else if (source != Source::backBuffer)
            return false;
        stamps = make({2, 1}, true);
        for (auto &t : images)
            t = make(region, false);
        map.resize(region.tiles());
        if (accel)
            gpu = make_vulkan_surface(region, device.get());
        return true;
    }

    void adaptive() { router.emplace(region); }
    Result comparison() const { return path; }
    Size size() const noexcept override { return region; }

    Status next(unsigned seq, Map out, std::stop_token stop) noexcept override try {
        if (stop.stop_requested())
            return Status::cancelled;
        if (lost || !valid())
            return retire();
        if (out.size() < map.size())
            return Status::invalid;
        if (seq <= last || seq > 0xffffff)
            return Status::stale;
        Direct3D11CaptureFrame frame{nullptr};
        Texture src;
        if (pool) {
            frame = pool.TryGetNextFrame();
            if (!frame)
                return Status::pending;
            auto s = frame.ContentSize();
            if (unsigned(s.Width) != full.width || unsigned(s.Height) != full.height)
                return retire();
            auto access =
                frame.Surface()
                    .as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
            check_hresult(access->GetInterface(__uuidof(ID3D11Texture2D), src.put_void()));
        } else {
            check_hresult(chain->GetBuffer(0, __uuidof(ID3D11Texture2D), src.put_void()));
        }
        D3D11_TEXTURE2D_DESC d{};
        src->GetDesc(&d);
        if (d.Width != full.width || d.Height != full.height || d.SampleDesc.Count != 1 ||
            d.Format != DXGI_FORMAT_B8G8R8A8_UNORM)
            return retire();
        if (!matches(src.get(), seq))
            return valid() ? Status::stale : retire();
        if (stop.stop_requested())
            return Status::cancelled;
        ctx->CopySubresourceRegion(images[slot].get(), 0, 0, 0, 0, src.get(), 0, &crop);
        auto accelerate = [&] {
            if (gpu->copy_pair(images[last ? slot ^ 1 : slot].get(), images[slot].get(), map))
                return Result::accelerated;
            gpu.reset();
            return Result::invalid;
        };
        auto host = [&] {
            cpu();
            return Result::cpu;
        };
        const bool baseline = router && !last;
        if (baseline) {
            // The first frame is identical to itself. Keep its texture for
            // the first real pair without dispatching or staging a copy.
            std::fill(map.begin(), map.end(), 0u);
            path = Result::cpu;
        } else if (router) {
            size_t bytes = region.width * region.height * 4;
            path = router->compare({routing::Storage::device, bytes * (staged ? 1 : 2),
                                    map.size() * 4}, map, bool(gpu), host, accelerate);
            if (path == Result::invalid)
                return retire();
        } else {
            path = gpu ? accelerate() : Result::invalid;
            if (!gpu)
                path = host();
        }
        if (!valid())
            return retire();
        if (stop.stop_requested())
            return Status::cancelled;
        std::copy(map.begin(), map.end(), out.begin());
        last = seq;
        slot ^= 1;
        staged = !baseline && path != Result::accelerated;
        return path == Result::accelerated ? Status::vulkan : Status::cpu;
    } catch (...) {
        return retire();
    }
};

std::unique_ptr<Capture> start(IDXGISwapChain *sc, Source src, unsigned x, unsigned y, Size req,
                               bool accel, bool adaptive) noexcept try {
    auto stream = std::make_unique<Capture>();
    if (!stream->init(sc, src, x, y, req, accel))
        return {};
    if (adaptive) stream->adaptive();
    return stream;
} catch (...) {
    return {};
}
} // namespace

std::unique_ptr<Stream> open(IDXGISwapChain *sc, Source src, unsigned x, unsigned y, Size req) noexcept {
    return start(sc, src, x, y, req, true, true);
}

std::unique_ptr<Stream> open(IDXGISwapChain *sc, Source src, unsigned x, unsigned y, Size req,
                             bool accel) noexcept {
    return start(sc, src, x, y, req, accel, false);
}
} // namespace md::graphics::windows

namespace md::graphics::routing {
std::unique_ptr<Stream> open_windows(IDXGISwapChain* sc, windows::Source src, unsigned x,
                                     unsigned y, Size req, bool accel) try {
    auto stream = windows::start(sc, src, x, y, req, accel, true);
    if (!stream) return {};
    auto size = stream->size();
    return wrap(size, [s = std::move(stream), initial = true](
        Request request, Map out, std::stop_token stop) mutable -> Reading {
        if (request.wait.count() || request.sequence > 0xffffff ||
            request.sequence <= request.after) return {State::invalid};
        using Status = windows::Status;
        switch (s->next(request.sequence, out, stop)) {
            case Status::cpu:
            case Status::vulkan:
                if (std::exchange(initial, false))
                    return {State::initial, Result::invalid, request.sequence};
                return {State::compared, s->comparison(), request.sequence};
            case Status::pending: return {State::pending};
            case Status::cancelled: return {State::cancelled};
            case Status::stale: return {State::stale};
            case Status::invalid: return {State::invalid};
            case Status::lost: return {State::failed};
        }
        return {State::failed};
    });
} catch (...) {
    return {};
}
} // namespace md::graphics::routing
