#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <dwmapi.h>
#include <d3d11.h>

#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>

#include <windows.graphics.capture.interop.h>

#include <algorithm>
#include <cstring>
#include <chrono>
#include <cstdio>
#include <stop_token>
#include <vector>
#include "../../graphics/vulkan/surface.hpp"

using namespace md::graphics;
using namespace winrt::Windows::Graphics::Capture;

using winrt::com_ptr;
#define CHECK(x)                                                                                       \
    do {                                                                                               \
        if (!(x)) {                                                                                    \
            std::fprintf(stderr, "failed at %d (%lu)\n", __LINE__, GetLastError());                    \
            std::exit(1);                                                                              \
        }                                                                                              \
    } while (0)

#include "../../graphics/capture_windows.hpp"
using namespace md::graphics::windows;
#ifdef TEST_SURFACE_FAILURE
namespace md::graphics {
extern std::stop_source late;
}
#endif
static constexpr Size full{3840, 2160};

static LRESULT CALLBACK proc(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_GETMINMAXINFO) {
        reinterpret_cast<MINMAXINFO *>(lp)->ptMaxTrackSize = {4096, 4096};
        return 0;
    }
    return DefWindowProcW(w, msg, wp, lp);
}
static void proof(Size size, Frame frame) {
    BITMAPINFOHEADER h{};
    h.biSize = sizeof h;
    h.biWidth = LONG(size.width);
    h.biHeight = -LONG(size.height);
    h.biPlanes = 1;
    h.biBitCount = 32;
    BITMAPFILEHEADER file{};
    file.bfType = 0x4d42;
    file.bfOffBits = sizeof file + sizeof h;
    file.bfSize = file.bfOffBits + DWORD(frame.bgra.size());
    FILE *out{};
    CHECK(!fopen_s(&out, "fixture.bmp", "wb"));
    CHECK(fwrite(&file, sizeof file, 1, out) == 1);
    CHECK(fwrite(&h, sizeof h, 1, out) == 1);
    CHECK(fwrite(frame.bgra.data(), frame.bgra.size(), 1, out) == 1);
    CHECK(!fclose(out));
}

static void test(HDESK) {

    WNDCLASSW wc{};
    wc.lpfnWndProc = proc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"PrivateChart";
    CHECK(RegisterClassW(&wc));
    HWND w = CreateWindowExW(WS_EX_NOACTIVATE, wc.lpszClassName, L"Chart", WS_POPUP, 0, 0, full.width,
                             full.height, nullptr, nullptr, wc.hInstance, nullptr);
    CHECK(w);
    ShowWindow(w, SW_SHOWNOACTIVATE);
    CHECK(UpdateWindow(w));
    DXGI_SWAP_CHAIN_DESC desc{};
    desc.BufferDesc.Width = full.width;
    desc.BufferDesc.Height = full.height;
    desc.BufferDesc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc.SampleDesc.Count = desc.BufferCount = 1;
    desc.OutputWindow = w;
    desc.Windowed = TRUE;
    com_ptr<ID3D11Device> dev;
    com_ptr<ID3D11DeviceContext> ctx;
    com_ptr<IDXGISwapChain> chain;
    CHECK(SUCCEEDED(D3D11CreateDeviceAndSwapChain(
        nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0,
        D3D11_SDK_VERSION, &desc, chain.put(), dev.put(), nullptr, ctx.put())));
    com_ptr<ID3D11Texture2D> target;
    CHECK(SUCCEEDED(chain->GetBuffer(0, __uuidof(ID3D11Texture2D), target.put_void())));
    constexpr unsigned left = 3583, top = 2031;
    std::vector<uint32_t> pixels(full.width * full.height);
    for (unsigned y = 0; y < full.height; ++y)
        for (unsigned x = 0; x < full.width; ++x) {
            unsigned color = 0x0d1a2b;
            if (y < 180)
                color = 0x19344b;
            if (y >= 64 && y < 116 && x > 110 && x < 610)
                color = 0x50ddbd;
            if (y > 320 && y < 1870 && x > 110 && x < 3730) {
                color = y % 200 < 3 ? 0x33516a : 0x142539;
                if (x % 150 > 25 && y > 1770 - (x / 150 * 389 % 1270))
                    color = x / 150 == 19 ? 0xffb84a : 0x45bfac;
            }
            pixels[y * full.width + x] = 0xff000000 | color;
        }
    auto paint = [&](unsigned n, bool clipped = false) {
        pixels.front() = 0xff000000 | n;
        pixels.back() = clipped ? 0 : 0xff000000 | (n ^ 0xffffff);
        for (unsigned y = 0; y < 32; ++y)
            for (unsigned x = 0; x < 256; ++x)
                pixels[(top + y) * full.width + left + x] =
                    n & (1u << (x / 32)) ? 0xffffb84a : 0xff316181;
        // Change outside the requested region, immediately next to its first column.
        pixels[top * full.width + left - 1] = 0xff000000 | n;
        ctx->UpdateSubresource(target.get(), 0, nullptr, pixels.data(), full.width * 4, 0);
    };
    auto present = [&] {
        auto hr = chain->Present(0, 0);
        CHECK(SUCCEEDED(hr));
        return unsigned(hr);
    };
    paint(1);
    printf("present=%08x\n", present());
    auto sc = chain.get();
    {
        try {
            auto factory =
                winrt::get_activation_factory<GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
            GraphicsCaptureItem item{nullptr};
            winrt::check_hresult(factory->CreateForWindow(w, winrt::guid_of<GraphicsCaptureItem>(),
                                                          winrt::put_abi(item)));
            auto size = item.Size();
            printf("WGC item=%dx%d\n", size.Width, size.Height);
        } catch (const winrt::hresult_error &e) {
            printf("WGC probe=%08x\n", unsigned(e.code().value));
        }
        auto stream = open(sc, Source::compositor, 0, 0, full, false);
        printf("WGC open=%d\n", bool(stream));
        if (stream) {
            paint(2);
            present();
            DwmFlush();
            std::vector<uint32_t> out(full.tiles());
            printf("WGC sample status=%d\n", int(stream->next(2, out)));
        }
    }
    constexpr auto back = Source::backBuffer;
    CHECK(!open(sc, back, 3840, 0, full, false));
    CHECK(!open(sc, back, 0, 0, {0, 1}, false));
    auto guard = open(sc, back, left, top, full, false);
    CHECK(guard && !open(sc, back, 0, 0, full, false));
    auto roi = guard->size();
    CHECK(roi.width == 257 && roi.height == 129);
    std::vector<uint32_t> canary(roi.tiles(), 7);
    auto out = canary;
    paint(3, true);
    CHECK(guard->next(3, out) == Status::stale);
    paint(3);
    CHECK(guard->next(4, out) == Status::stale);
    CHECK(guard->next(3, {}) == Status::invalid);
    std::stop_source stop;
    stop.request_stop();
    CHECK(guard->next(3, out, stop.get_token()) == Status::cancelled && out == canary);
    CHECK(guard->next(3, out) == Status::cpu);
    CHECK(guard->next(3, canary) == Status::stale);
    guard.reset();
#ifdef TEST_SURFACE_FAILURE
    auto fault = open(sc, back, left, top, full, true);
    CHECK(fault && fault->next(3, out) == Status::vulkan);
    paint(4);
    CHECK(fault->next(4, canary, late.get_token()) == Status::cancelled);
    CHECK(canary == std::vector<uint32_t>(roi.tiles(), 7));
    paint(5);
    CHECK(fault->next(5, out) == Status::cpu);
    // 3 XOR 5 changes bits 1 and 2. Frame 4 must not be the baseline.
    std::vector<uint32_t> want(roi.tiles());
    want[1] = want[2] = want.back() = 1;
    CHECK(out == want);
    paint(6);
    CHECK(fault->next(6, out) == Status::cpu);
    CHECK(DestroyWindow(w));
    CHECK(fault->next(7, out) == Status::lost);
    printf("PASS late cancellation, fallback continuity and destruction\n");
#else
    {
        using routing::State;
        auto adaptive = routing::open_windows(sc, back, left, top, full, true);
        CHECK(adaptive && adaptive->read({0, 3}, canary).state == State::initial);
        CHECK(canary == std::vector<uint32_t>(roi.tiles(), 7));
        for (unsigned seq = 4; seq <= 20; ++seq) {
            paint(seq);
            auto r = adaptive->read({seq - 1, seq}, out);
            CHECK(r.state == State::compared && r.stamp == seq);
            std::vector<uint32_t> want(roi.tiles());
            want.back() = 1;
            for (unsigned bit = 0; bit < 8; ++bit)
                want[bit] = ((seq ^ (seq - 1)) >> bit) & 1;
            CHECK(out == want);
        }
        CHECK(adaptive->read({20, 20}, canary).state == State::invalid);
        paint(21, true);
        CHECK(adaptive->read({20, 21}, canary).state == State::stale);
        CHECK(canary == std::vector<uint32_t>(roi.tiles(), 7));
    }
    unsigned n = 3;
    for (int round = 0; round < 4; ++round)
        for (int k = 0; k < 4; ++k) {
            int mode = round % 2 ? 3 - k : k;
            bool crop = mode & 1, accel = mode & 2;
            auto stream = open(sc, back, crop ? left : 0, crop ? top : 0, {UINT_MAX, UINT_MAX}, accel);
            CHECK(stream);
            Size size = stream->size();
            std::vector<uint32_t> map(size.tiles() + 1, 42);
            std::vector<double> samples;
            unsigned gpu = 0;
            for (int i = -6; i < 100; ++i) {
                paint(++n);
                // Complete the fixture upload before timing the observation.
                D3D11_QUERY_DESC query{D3D11_QUERY_EVENT, 0};
                com_ptr<ID3D11Query> fence;
                CHECK(SUCCEEDED(dev->CreateQuery(&query, fence.put())));
                ctx->End(fence.get());
                auto start = std::chrono::steady_clock::now();
                HRESULT hr;
                while ((hr = ctx->GetData(fence.get(), nullptr, 0, 0)) == S_FALSE)
                    CHECK(std::chrono::steady_clock::now() - start < std::chrono::seconds(3));
                CHECK(hr == S_OK);
                start = std::chrono::steady_clock::now();
                auto result = stream->next(n, map);
                double us =
                    std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start)
                        .count();
                CHECK(result == Status::cpu || (accel && result == Status::vulkan));
                if (i >= 0) {
                    samples.push_back(us);
                    gpu += result == Status::vulkan;
                }
                std::vector<uint32_t> want(size.tiles() + 1, 0);
                want.back() = 42;
                auto mark = [&](unsigned x, unsigned y) {
                    want[y / 32 * ((size.width + 31) / 32) + x / 32] = 1;
                };
                if (i != -6) {
                    mark(size.width - 1, size.height - 1);
                    if (!crop) {
                        mark(0, 0);
                        mark(left - 1, top);
                    }
                    for (unsigned bit = 0; bit < 8; ++bit)
                        if ((n ^ (n - 1)) & (1u << bit)) {
                            unsigned x = (crop ? 0 : left) + 32 * bit, y = crop ? 0 : top;
                            mark(x, y);
                            mark(x + 31, y);
                            mark(x, y + 31);
                            mark(x + 31, y + 31);
                        }
                }
                CHECK(map == want);
                if (round == 0 && k == 0 && i == 99) {
                    D3D11_TEXTURE2D_DESC td{};
                    target->GetDesc(&td);
                    td.BindFlags = td.MiscFlags = 0;
                    td.Usage = D3D11_USAGE_STAGING;
                    td.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                    com_ptr<ID3D11Texture2D> read;
                    CHECK(SUCCEEDED(dev->CreateTexture2D(&td, nullptr, read.put())));
                    ctx->CopyResource(read.get(), target.get());
                    D3D11_MAPPED_SUBRESOURCE m{};
                    CHECK(SUCCEEDED(ctx->Map(read.get(), 0, D3D11_MAP_READ, 0, &m)));
                    for (unsigned row = 0; row < full.height; ++row)
                        CHECK(!memcmp(static_cast<uint8_t *>(m.pData) + row * m.RowPitch,
                                      pixels.data() + row * full.width, full.width * 4));
                    ctx->Unmap(read.get(), 0);
                    proof(full, {{reinterpret_cast<const uint8_t *>(pixels.data()), pixels.size() * 4},
                                 full.width * 4});
                }
                present();
            }
            std::sort(samples.begin(), samples.end());
            printf("round=%d crop=%d accel=%d gpu=%u p50=%.2f p95=%.2f\n", round, crop, accel, gpu,
                   samples[49], samples[94]);
        }
    auto end = open(sc, back, left, top, full, true);
    CHECK(end);
    CHECK(SetWindowPos(w, nullptr, 0, 0, 256, 192, SWP_NOACTIVATE | SWP_NOZORDER));
    CHECK(end->next(n + 1, out) == Status::lost);
    CHECK(DestroyWindow(w));
    CHECK(end->next(n + 1, out) == Status::lost);
    printf("PASS\n");
#endif
}
int wmain(int argc, wchar_t **argv) {
    if (argc == 2) {
        auto desk = GetThreadDesktop(GetCurrentThreadId());
        wchar_t actual[64];
        DWORD length{};
        CHECK(GetUserObjectInformationW(desk, UOI_NAME, actual, sizeof actual, &length));
        CHECK(wcslen(actual) == 38 && actual[0] == L'{' && wcscmp(actual, argv[1]) == 0);
        winrt::init_apartment();
        test(desk);
        winrt::uninit_apartment();
        return 0;
    }
    CHECK(argc == 1);
    GUID id{};
    CHECK(SUCCEEDED(CoCreateGuid(&id)));
    wchar_t name[40];
    CHECK(StringFromGUID2(id, name, 40));
    auto desk =
        CreateDesktopW(name, nullptr, nullptr, 0,
                       DESKTOP_CREATEWINDOW | DESKTOP_READOBJECTS | DESKTOP_WRITEOBJECTS, nullptr);
    CHECK(desk);
    wchar_t path[MAX_PATH], cmd[128];
    auto count = GetModuleFileNameW(nullptr, path, MAX_PATH);
    CHECK(count && count < MAX_PATH);
    swprintf_s(cmd, L"fixture %s", name);
    STARTUPINFOW startup{sizeof startup};
    startup.lpDesktop = name;
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    startup.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    PROCESS_INFORMATION child{};
    CHECK(CreateProcessW(path, cmd, nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr,
                         &startup, &child));
    CHECK(WaitForSingleObject(child.hProcess, INFINITE) == WAIT_OBJECT_0);
    DWORD result{};
    CHECK(GetExitCodeProcess(child.hProcess, &result));
    CloseHandle(child.hProcess);
    CloseHandle(child.hThread);
    CHECK(CloseDesktop(desk));
    return result;
}
