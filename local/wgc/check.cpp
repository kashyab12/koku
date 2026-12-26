#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <dwmapi.h>
#include <d3d11.h>
#include <psapi.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <algorithm>
#include <cstring>
#include <chrono>
#include <cstdio>
#include <stop_token>
#include <vector>
#include "../../graphics/vulkan/surface.hpp"

using namespace md::graphics;
using namespace winrt::Windows::Graphics::Capture;
using namespace winrt::Windows::Graphics::DirectX;
using winrt::com_ptr;
#define CHECK(x)                                                                                        \
    do {                                                                                                \
        if (!(x)) {                                                                                     \
            std::fprintf(stderr, "failed at %d (%lu)\n", __LINE__, GetLastError());                     \
            std::exit(1);                                                                               \
        }                                                                                               \
    } while (0)

static unsigned sequence;
static std::stop_source *interrupt;
static void draw(HWND window, HDC dc) {
    RECT r{};
    CHECK(GetClientRect(window, &r));
    auto brush = GetStockObject(DC_BRUSH);
    SetDCBrushColor(dc, RGB(22, 40, 68));
    CHECK(FillRect(dc, &r, (HBRUSH)brush));
    unsigned code = sequence;
    for (int i = 0; i < 16; ++i) {
        RECT bit{i * 16, 0, i * 16 + 16, 16};
        SetDCBrushColor(dc, code & 1 ? RGB(255, 185, 32) : RGB(46, 168, 210));
        CHECK(FillRect(dc, &bit, (HBRUSH)brush));
        code >>= 1;
    }
    RECT corner{r.right - 1, r.bottom - 1, r.right, r.bottom};
    SetDCBrushColor(dc, RGB(sequence & 255, sequence >> 8, 220));
    CHECK(FillRect(dc, &corner, (HBRUSH)brush));
    if (interrupt)
        interrupt->request_stop();
}

static LRESULT CALLBACK proc(HWND window, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_GETMINMAXINFO) {
        reinterpret_cast<MINMAXINFO *>(lp)->ptMaxTrackSize = {4096, 4096};
        return 0;
    }
    if (msg == WM_PRINT || msg == WM_PRINTCLIENT) {
        draw(window, (HDC)wp);
        return 0;
    }
    if (msg == WM_PAINT) {
        PAINTSTRUCT ps{};
        auto dc = BeginPaint(window, &ps);
        draw(window, dc);
        EndPaint(window, &ps);
        return 0;
    }
    return DefWindowProcW(window, msg, wp, lp);
}

static void probe(HWND window, com_ptr<ID3D11Device> device) {
    RECT bounds{}, frame{};
    BOOL composition{};
    DWORD cloak{};
    CHECK(GetWindowRect(window, &bounds));
    auto flush = DwmFlush();
    auto c = DwmIsCompositionEnabled(&composition);
    auto a = DwmGetWindowAttribute(window, DWMWA_CLOAKED, &cloak, sizeof cloak);
    auto b = DwmGetWindowAttribute(window, DWMWA_EXTENDED_FRAME_BOUNDS, &frame, sizeof frame);
    printf(
        "visible=%d rect=%ldx%ld flush=%08lx composition=%08lx/%d cloak=%08lx/%lu frame=%08lx/%ldx%ld\n",
        IsWindowVisible(window), bounds.right - bounds.left, bounds.bottom - bounds.top, flush, c,
        composition, a, cloak, b, frame.right - frame.left, frame.bottom - frame.top);

    auto sink = CreateWindowExW(WS_EX_NOACTIVATE, L"GeneratedTiles", L"Sink", WS_POPUP, 0, 0, 256, 192,
                                nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    CHECK(sink);
    HTHUMBNAIL thumb{};
    SIZE source{};
    auto registered = DwmRegisterThumbnail(sink, window, &thumb);
    auto query = FAILED(registered) ? registered : DwmQueryThumbnailSourceSize(thumb, &source);
    printf("thumbnail=%08lx/%08lx/%ldx%ld\n", registered, query, source.cx, source.cy);
    if (SUCCEEDED(registered))
        CHECK(SUCCEEDED(DwmUnregisterThumbnail(thumb)));
    CHECK(DestroyWindow(sink));
    try {
        printf("supported=%d\n", GraphicsCaptureSession::IsSupported());
        auto factory = winrt::get_activation_factory<GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
        GraphicsCaptureItem item{nullptr};
        winrt::check_hresult(factory->CreateForWindow(window, winrt::guid_of<GraphicsCaptureItem>(),
                                                      winrt::put_abi(item)));
        auto size = item.Size();
        printf("item=%dx%d\n", size.Width, size.Height);
        com_ptr<IDXGIDevice> dxgi = device.as<IDXGIDevice>();
        winrt::com_ptr<IInspectable> inspectable;
        winrt::check_hresult(CreateDirect3D11DeviceFromDXGIDevice(dxgi.get(), inspectable.put()));
        auto d = inspectable.as<Direct3D11::IDirect3DDevice>();
        if (!size.Width || !size.Height)
            size = {bounds.right - bounds.left, bounds.bottom - bounds.top};
        printf("pool ");
        auto pool = Direct3D11CaptureFramePool::CreateFreeThreaded(
            d, DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
        printf("session ");
        auto session = pool.CreateCaptureSession(item);
        printf("created\n");
        session.Close();
        pool.Close();
    } catch (const winrt::hresult_error &e) {
        printf("probe=%08x\n", unsigned(e.code().value));
    }
}

// Private fixture contract. The owner thread paints the entire client area,
// including a monotonic sequence stamp. Never infer freshness from PrintWindow.
struct Bitmap {
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP image{};
    HGDIOBJ old{};
    uint32_t *pixels{};
    explicit Bitmap(Size size) {
        BITMAPINFO info{};
        auto &h = info.bmiHeader;
        h.biSize = sizeof h;
        h.biWidth = LONG(size.width);
        h.biHeight = -LONG(size.height);
        h.biPlanes = 1;
        h.biBitCount = 32;
        void *data{};
        CHECK(dc);
        image = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &data, nullptr, 0);
        CHECK(image && data);
        pixels = static_cast<uint32_t *>(data);
        old = SelectObject(dc, image);
        CHECK(old);
    }
    Bitmap(const Bitmap &) = delete;
    Bitmap &operator=(const Bitmap &) = delete;
    ~Bitmap() {
        SelectObject(dc, old);
        DeleteObject(image);
        DeleteDC(dc);
    }
};

enum class Status { ok, stale, resized, closed, cancelled, failed };
class Capture {
    HWND window;
    Size size;
    Bitmap images[2];
    unsigned slot{}, last{};
    bool ready{}, retired{}, direct;
    std::vector<uint32_t> scratch;
    com_ptr<ID3D11Texture2D> staging;
    com_ptr<ID3D11DeviceContext> context;
    std::unique_ptr<VulkanSurface> gpu;

    Frame frame(unsigned i) const {
        size_t stride = size.width * 4;
        return {{reinterpret_cast<const uint8_t *>(images[i].pixels), stride * size.height}, stride};
    }
    static bool upload(void *arg, ID3D11Texture2D *a, ID3D11Texture2D *b) noexcept {
        auto &self = *static_cast<Capture *>(arg);
        D3D11_MAPPED_SUBRESOURCE mapped{};
        auto src = self.staging.get();
        if (FAILED(self.context->Map(src, 0, D3D11_MAP_WRITE, 0, &mapped)))
            return false;
        auto image = self.frame(self.slot);
        for (unsigned y = 0; y < self.size.height; ++y)
            std::memcpy(static_cast<uint8_t *>(mapped.pData) + y * mapped.RowPitch,
                        image.bgra.data() + y * image.stride, image.stride);
        self.context->Unmap(src, 0);
        if (!self.ready || !self.slot)
            self.context->CopyResource(a, src);
        if (!self.ready || self.slot)
            self.context->CopyResource(b, src);
        return true;
    }
    Status geometry() const {
        RECT r{};
        if (GetWindowThreadProcessId(window, nullptr) != GetCurrentThreadId() ||
            !GetClientRect(window, &r))
            return Status::closed;
        if (unsigned(r.right) != size.width || unsigned(r.bottom) != size.height)
            return Status::resized;
        return Status::ok;
    }

  public:
    Capture(HWND w, Size s, ID3D11Device *device, bool client = false)
        : window(w), size(s), images{Bitmap(s), Bitmap(s)}, direct(client), scratch(s.tiles()) {
        CHECK(size.tiles() && size.width >= 256 && size.height >= 32);
        if (device) {
            device->GetImmediateContext(context.put());
            D3D11_TEXTURE2D_DESC desc{};
            desc.Width = s.width;
            desc.Height = s.height;
            desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
            desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
            desc.Usage = D3D11_USAGE_STAGING;
            desc.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
            CHECK(SUCCEEDED(device->CreateTexture2D(&desc, nullptr, staging.put())));
            gpu = make_vulkan_surface(size, device);
            CHECK(gpu);
        }
    }
    Frame latest() const {
        CHECK(ready);
        return frame(slot ^ 1);
    }

    // First success compares the new image to itself. A cancellation during
    // GPU submission retires the pair because a slot may already have changed.
    Status next(unsigned expected, Map out, std::stop_token stop = {}) {
        if (stop.stop_requested())
            return Status::cancelled;
        if (retired || out.size() < scratch.size())
            return Status::failed;
        if (auto state = geometry(); state != Status::ok)
            return state;
        if (expected > 65535 || (ready && expected <= last))
            return Status::stale;
        auto &dst = images[slot];
        auto &stamp = dst.pixels[size.width * size.height - 1];
        stamp = 0;
        if (direct)
            SendMessageW(window, WM_PRINTCLIENT, reinterpret_cast<WPARAM>(dst.dc), PRF_CLIENT);
        else if (!PrintWindow(window, dst.dc, PW_CLIENTONLY))
            return Status::failed;
        if (!GdiFlush())
            return Status::failed;
        if (auto state = geometry(); state != Status::ok)
            return state;
        if (stop.stop_requested())
            return Status::cancelled;
        if ((stamp & 0xffffff) != (((expected & 255) << 16) | (expected & 0xff00) | 220))
            return Status::stale;
        if (gpu) {
            if (!gpu->produce(upload, this, scratch)) {
                retired = true;
                return Status::failed;
            }
        } else if (compare(size, frame(ready ? slot ^ 1 : slot), frame(slot), scratch) != Result::cpu)
            return Status::failed;
        if (stop.stop_requested()) {
            retired = bool(gpu);
            return Status::cancelled;
        }
        std::copy(scratch.begin(), scratch.end(), out.begin());
        last = expected;
        ready = true;
        slot ^= 1;
        return Status::ok;
    }
};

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

static void verify_image(Size size, Frame image, unsigned value) {
    auto pixels = reinterpret_cast<const uint32_t *>(image.bgra.data());
    for (unsigned y = 0; y < size.height; ++y) {
        for (unsigned x = 0; x < size.width; ++x) {
            unsigned color = 0x162844;
            if (x < 256 && y < 16)
                color = value & (1u << (x / 16)) ? 0xffb920 : 0x2ea8d2;
            if (x + 1 == size.width && y + 1 == size.height)
                color = ((value & 255) << 16) | (value & 0xff00) | 220;
            CHECK((pixels[y * size.width + x] & 0xffffff) == color);
        }
    }
}

static void verify(Size size, Map map, unsigned delta) {
    for (unsigned i = 0; i < size.tiles(); ++i) {
        bool changed = (i < 8 && ((delta >> (2 * i)) & 3)) || (i == size.tiles() - 1 && delta);
        CHECK(map[i] == unsigned(changed));
    }
    CHECK(map[size.tiles()] == 42);
}

static void resize(HWND window, Size size) {
    CHECK(SetWindowPos(window, nullptr, 0, 0, size.width, size.height, SWP_NOACTIVATE | SWP_NOZORDER));
    RECT actual{};
    CHECK(GetClientRect(window, &actual));
    CHECK(SUCCEEDED(DwmFlush()));
    printf("resize=%ldx%ld\n", actual.right, actual.bottom);
    CHECK(actual.right == LONG(size.width) && actual.bottom == LONG(size.height));
    CHECK(RedrawWindow(window, nullptr, nullptr, RDW_INVALIDATE | RDW_UPDATENOW));
}

static void memory(const char *stage) {
    PROCESS_MEMORY_COUNTERS_EX m{};
    DWORD handles{};
    CHECK(GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&m, sizeof m));
    CHECK(GetProcessHandleCount(GetCurrentProcess(), &handles));
    printf("memory %s private=%zu working=%zu handles=%lu gdi=%lu\n", stage, m.PrivateUsage,
           m.WorkingSetSize, handles, GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS));
}

static void exercise(HWND window, ID3D11Device *device, Size size, int run, bool direct) {
    Capture capture(window, size, device, direct);
    std::vector<uint32_t> map(size.tiles() + 1, 42);
    sequence = 0;
    auto first = capture.next(sequence, map);
    CHECK(first == Status::ok);
    verify(size, map, 0);
    verify_image(size, capture.latest(), sequence);
    auto before = map;
    CHECK(capture.next(0, map) == Status::stale);
    CHECK(capture.next(1, map) == Status::stale);
    std::stop_source cancel;
    cancel.request_stop();
    CHECK(capture.next(1, map, cancel.get_token()) == Status::cancelled);
    CHECK(capture.next(1, Map{}) == Status::failed);
    std::stop_source during;
    interrupt = &during;
    sequence = 1;
    CHECK(capture.next(1, map, during.get_token()) == Status::cancelled);
    interrupt = nullptr;
    CHECK(before == map);
    using Clock = std::chrono::steady_clock;
    std::vector<double> elapsed;
    for (unsigned n = 1; n <= 106; ++n) {
        sequence = n * 509;
        auto start = Clock::now();
        auto status = capture.next(sequence, map);
        auto us = std::chrono::duration<double, std::micro>(Clock::now() - start).count();
        CHECK(status == Status::ok);
        verify(size, map, sequence ^ ((n - 1) * 509));
        if (n > 6)
            elapsed.push_back(us);
        if (n == 106)
            verify_image(size, capture.latest(), sequence);
        if (!direct && device && size.width == 256 && n == 47 && run == 1)
            proof(size, capture.latest());
    }
    std::sort(elapsed.begin(), elapsed.end());
    printf("run=%d %ux%u %s %s n=%zu p50=%.2f p95=%.2f us\n", run, size.width, size.height,
           direct ? "client" : "print", device ? "vulkan" : "cpu", elapsed.size(), elapsed[49],
           elapsed[94]);
}

static void tests(HWND window, ID3D11Device *device) {
    Size tiny{256, 192}, hd{1920, 1080};
    resize(window, tiny);
    {
        Capture capture(window, tiny, device);
        std::vector<uint32_t> map(tiny.tiles(), 42);
        CHECK(capture.next(0, map) == Status::ok);
        resize(window, hd);
        CHECK(capture.next(1, map) == Status::resized);
        CHECK(map == std::vector<uint32_t>(tiny.tiles()));
    }
    for (Size size : {tiny, hd, Size{3840, 2160}}) {
        resize(window, size);
        // The initial 4K PrintWindow after resize can omit the corner.
        // Probe once, record the outcome and keep it out of both timing arms.
        if (size.width == 3840) {
            Capture probe4k(window, size, device);
            std::vector<uint32_t> map(size.tiles(), 42);
            sequence = 0;
            auto status = probe4k.next(sequence, map);
            if (status == Status::stale) {
                CHECK(map == std::vector<uint32_t>(size.tiles(), 42));
                printf("4K PrintWindow after resize missing stamp\n");
            } else {
                CHECK(status == Status::ok);
                verify_image(size, probe4k.latest(), sequence);
                printf("4K PrintWindow after resize complete\n");
            }
        }
        for (int run = 1; run <= 4; ++run) {
            for (bool direct : {run % 2 == 0, run % 2 != 0}) {
                if (size.width == 3840 && !direct)
                    continue;
                exercise(window, run % 2 ? device : nullptr, size, run, direct);
                exercise(window, run % 2 ? nullptr : device, size, run, direct);
            }
            memory("after_round");
        }
    }
    resize(window, tiny);
    Capture capture(window, tiny, device);
    CHECK(DestroyWindow(window));
    std::vector<uint32_t> map(tiny.tiles(), 42);
    CHECK(capture.next(1, map) == Status::closed);
    CHECK(map == std::vector<uint32_t>(tiny.tiles(), 42));
}

static void test(HDESK desk) {
    CHECK(SetThreadDesktop(desk));
    winrt::init_apartment();
    WNDCLASSW wc{};
    wc.lpfnWndProc = proc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"GeneratedTiles";
    CHECK(RegisterClassW(&wc));
    HWND window = CreateWindowExW(WS_EX_NOACTIVATE, wc.lpszClassName, L"Generated tiles", WS_POPUP, 0, 0,
                                  256, 192, nullptr, nullptr, wc.hInstance, nullptr);
    CHECK(window);
    ShowWindow(window, SW_SHOWNOACTIVATE);
    CHECK(UpdateWindow(window));
    com_ptr<ID3D11Device> device;
    CHECK(SUCCEEDED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr,
                                      D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION,
                                      device.put(), nullptr, nullptr)));
    com_ptr<IDXGIAdapter> adapter;
    CHECK(SUCCEEDED(device.as<IDXGIDevice>()->GetAdapter(adapter.put())));
    DXGI_ADAPTER_DESC desc{};
    CHECK(SUCCEEDED(adapter->GetDesc(&desc)));
    printf("adapter=%ls\n", desc.Description);
    probe(window, device);
    resize(window, {1920, 1080});
    probe(window, device);
    tests(window, device.get());
    adapter = nullptr;
    device = nullptr;
    memory("done");
    printf("PASS\n");
    winrt::uninit_apartment();
}

int wmain(int argc, wchar_t **argv) {
    if (argc == 2) {
        auto desk = GetThreadDesktop(GetCurrentThreadId());
        wchar_t actual[64];
        DWORD length{};
        CHECK(GetUserObjectInformationW(desk, UOI_NAME, actual, sizeof actual, &length));
        CHECK(wcslen(actual) == 38 && actual[0] == L'{' && wcscmp(actual, argv[1]) == 0);
        test(desk);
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
    CHECK(CreateProcessW(path, cmd, nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &startup,
                         &child));
    CHECK(WaitForSingleObject(child.hProcess, INFINITE) == WAIT_OBJECT_0);
    DWORD result{};
    CHECK(GetExitCodeProcess(child.hProcess, &result));
    CloseHandle(child.hProcess);
    CloseHandle(child.hThread);
    CHECK(CloseDesktop(desk));
    return result;
}
