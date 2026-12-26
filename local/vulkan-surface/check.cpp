#include "../../graphics/vulkan/surface.hpp"
#include "../../graphics/vulkan/diff.hpp"
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace md::graphics;
using Microsoft::WRL::ComPtr;
using Clock = std::chrono::steady_clock;
using Bytes = std::vector<uint8_t>;
using Tiles = std::vector<uint32_t>;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "failed line %d\n", __LINE__); std::exit(1); } } while (0)

static double us(Clock::time_point start) {
    return std::chrono::duration<double, std::micro>(Clock::now() - start).count();
}

static uint64_t cycles() {
    ULONG64 count;
    CHECK(QueryProcessCycleTime(GetCurrentProcess(), &count));
    return count;
}

static uint64_t cpu() {
    FILETIME created, exited, kernel, user;
    CHECK(GetProcessTimes(GetCurrentProcess(), &created, &exited, &kernel, &user));
    auto ticks = [](FILETIME t) { return (uint64_t(t.dwHighDateTime) << 32) | t.dwLowDateTime; };
    return ticks(kernel) + ticks(user);
}

struct Fixture {
    Size size;
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    unsigned stride = 4 * size.width;
    Bytes a = Bytes(stride * size.height), b;
    Tiles expected = Tiles(size.tiles()), out = Tiles(size.tiles() + 1, 42);
    ComPtr<ID3D11Texture2D> x, y, read[2];

    ComPtr<ID3D11Texture2D> texture(const Bytes* pixels, unsigned width) {
        D3D11_TEXTURE2D_DESC desc{};
        desc.Width = width;
        desc.Height = size.height;
        desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
        desc.ArraySize = desc.MipLevels = desc.SampleDesc.Count = 1;
        if (!pixels) {
            desc.Usage = D3D11_USAGE_STAGING;
            desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        }
        D3D11_SUBRESOURCE_DATA data{pixels ? pixels->data() : nullptr, stride};
        ComPtr<ID3D11Texture2D> result;
        CHECK(SUCCEEDED(device->CreateTexture2D(&desc, pixels ? &data : nullptr, &result)));
        return result;
    }

    Fixture(Size s, ID3D11Device* owner, int density) : size(s), device(owner) {
        device->GetImmediateContext(&ctx);
        for (size_t i = 0; i < a.size(); ++i) a[i] = uint8_t(i * 73 + i / 256);
        b = a;
        if (density == 100) {
            for (size_t i = 3; i < b.size(); i += 4) b[i] ^= 1;
        } else if (density) {
            unsigned index = 0;
            for (unsigned row = 0; row < s.height; row += tile)
                for (unsigned col = 0; col < s.width; col += tile)
                    if (index++ % 10 == 0)
                        b[stride * (std::min(row + tile, s.height) - 1) +
                          std::min(col + tile, s.width) * 4 - 1] ^= 1;
        }
        x = texture(&a, size.width);
        y = texture(&b, size.width);
        for (auto& t : read) t = texture(nullptr, size.width);
        oracle();
    }

    void oracle() {
        CHECK(compare(size, {a, stride}, {b, stride}, expected) == Result::cpu);
    }

    void verify() {
        CHECK(out.back() == 42 && std::equal(expected.begin(), expected.end(), out.begin()));
    }

    static bool write(void* data, ID3D11Texture2D* x, ID3D11Texture2D* y) noexcept {
        auto& f = *static_cast<Fixture*>(data);
        f.ctx->UpdateSubresource(x, 0, nullptr, f.a.data(), f.stride, 0);
        f.ctx->UpdateSubresource(y, 0, nullptr, f.b.data(), f.stride, 0);
        return true;
    }

    void staged(VulkanPair* upload) {
        ctx->CopyResource(read[0].Get(), x.Get());
        ctx->CopyResource(read[1].Get(), y.Get());
        D3D11_MAPPED_SUBRESOURCE mapped[2];
        Frame frames[2];
        for (int i = 0; i < 2; ++i) {
            CHECK(SUCCEEDED(ctx->Map(read[i].Get(), 0, D3D11_MAP_READ, 0, &mapped[i])));
            auto row = mapped[i].RowPitch;
            frames[i] = {{static_cast<uint8_t*>(mapped[i].pData), size_t(row) * size.height}, row};
        }
        if (upload) {
            CHECK(mapped[0].RowPitch == stride && mapped[1].RowPitch == stride);
            CHECK(upload->compare(frames[0].bgra, frames[1].bgra, out) == Result::accelerated);
        } else {
            CHECK(compare(size, frames[0], frames[1], out) == Result::cpu);
        }
        for (auto& t : read) ctx->Unmap(t.Get(), 0);
    }
};

static void tests(ID3D11Device* device) {
    CHECK(!make_vulkan_surface({0, 1}, device));
    CHECK(!make_vulkan_surface({1, 1}, nullptr));
    CHECK(!make_vulkan_surface({8192, 8192}, device));
    // The workspace owns its D3D references even after the caller drops theirs.
    ComPtr<ID3D11Device> other;
    CHECK(SUCCEEDED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr,
          D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION, &other, nullptr, nullptr)));
    auto independent = make_vulkan_surface({1, 1}, other.Get());
    CHECK(independent);
    other.Reset();
    Fixture foreign({1, 1}, device, 0);
    CHECK(!independent->copy_pair(foreign.x.Get(), foreign.y.Get(), foreign.out));
    CHECK(independent->produce([](void*, ID3D11Texture2D* a, ID3D11Texture2D* b) noexcept {
        ComPtr<ID3D11Device> owner;
        ComPtr<ID3D11DeviceContext> ctx;
        a->GetDevice(&owner);
        owner->GetImmediateContext(&ctx);
        uint32_t pixel = 0;
        ctx->UpdateSubresource(a, 0, nullptr, &pixel, 4, 0);
        ctx->UpdateSubresource(b, 0, nullptr, &pixel, 4, 0);
        return true;
    }, nullptr, foreign.out));
    foreign.verify();
    independent.reset();

    for (Size size : {Size{1, 1}, Size{33, 35}, Size{129, 64}}) {
        Fixture f(size, device, 0);
        auto pair = make_vulkan_surface(size, device);
        CHECK(pair);
        CHECK(!pair->copy_pair(f.x.Get(), f.y.Get(), Map(f.out).first(size.tiles() - 1)));
        auto wide = f.texture(nullptr, size.width + 1);
        CHECK(!pair->copy_pair(wide.Get(), f.y.Get(), f.out));
        CHECK(!pair->copy_pair(nullptr, f.y.Get(), f.out));
        CHECK(f.out == Tiles(f.out.size(), 42));
        for (unsigned i = 0; i < 128; ++i) {
            f.b = f.a;
            if (i % 2) {
                auto pixel = i % 4 == 1 ? size.tiles() % (f.a.size() / 4) : f.a.size() / 4 - 1;
                f.b[pixel * 4 + (i / 2) % 4] ^= 1;
            }
            f.oracle();
            CHECK(pair->produce(Fixture::write, &f, f.out));
            f.verify();
            f.ctx->UpdateSubresource(f.y.Get(), 0, nullptr, f.b.data(), f.stride, 0);
            CHECK(pair->copy_pair(f.x.Get(), f.y.Get(), f.out));
            f.verify();
        }
        f.x.Reset();
        f.y.Reset();
        std::fill(f.out.begin(), f.out.end(), 42);
        CHECK(!pair->produce([](void*, auto*, auto*) noexcept { return false; }, nullptr, f.out));
        CHECK(!pair->produce(Fixture::write, &f, f.out));
        CHECK(f.out == Tiles(f.out.size(), 42));
        pair.reset();
        CHECK(compare(size, {f.a, f.stride}, {f.b, f.stride}, f.out) == Result::cpu);
        f.verify();
    }
}

static void bench(ID3D11Device* device, int density) {
    Fixture f({3840, 2160}, device, density);
    auto start = Clock::now();
    auto pair = make_vulkan_surface(f.size, device);
    CHECK(pair && pair->copy_pair(f.x.Get(), f.y.Get(), f.out));
    auto first = us(start);
    f.verify();
    auto upload = make_vulkan(f.size);
    CHECK(upload);
    auto measure = [&](const char* name, auto op) {
        constexpr int n = 200;
        std::vector<double> times(n);
        op();
        f.verify();
        auto begin = cpu();
        auto initial = cycles();
        for (double& t : times) {
            auto before = Clock::now();
            op();
            t = us(before);
            f.verify();
        }
        double per_call = double(cycles() - initial) / n;
        double used = (cpu() - begin) / 10.0 / n;
        std::sort(times.begin(), times.end());
        std::printf("%d,%s,%d,%.2f,%.2f,%.2f,%.2f,%.2f\n", density, name, n,
                    times[n / 2], times[n * 95 / 100 - 1], used, per_call, first);
    };
    measure("shared_reuse", [&] {
        CHECK(pair->produce([](void*, auto*, auto*) noexcept { return true; }, nullptr, f.out));
    });
    measure("one_copy", [&] {
        CHECK(pair->produce([](void* data, ID3D11Texture2D*, ID3D11Texture2D* dest) noexcept {
            auto& fixture = *static_cast<Fixture*>(data);
            fixture.ctx->CopyResource(dest, fixture.y.Get());
            return true;
        }, &f, f.out));
    });
    measure("gpu_copy", [&] { CHECK(pair->copy_pair(f.x.Get(), f.y.Get(), f.out)); });
    measure("stage_cpu", [&] { f.staged(nullptr); });
    measure("stage_upload", [&] { f.staged(upload.get()); });
    measure("host_cpu", [&] {
        CHECK(compare(f.size, {f.a, f.stride}, {f.b, f.stride}, f.out) == Result::cpu);
    });
    measure("host_upload", [&] { CHECK(upload->compare(f.a, f.b, f.out) == Result::accelerated); });
    measure("host_d3d", [&] { CHECK(pair->produce(Fixture::write, &f, f.out)); });
}

int main(int argc, char** argv) {
    ComPtr<ID3D11Device> device;
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr,
        D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION, &device, nullptr, nullptr)))
        return 77;
    ComPtr<IDXGIDevice> dx;
    ComPtr<IDXGIAdapter> adapter;
    DXGI_ADAPTER_DESC desc;
    CHECK(SUCCEEDED(device.As(&dx)) && SUCCEEDED(dx->GetAdapter(&adapter)) &&
          SUCCEEDED(adapter->GetDesc(&desc)));
    std::fprintf(stderr, "%ls\n", desc.Description);
    if (argc == 2) {
        bench(device.Get(), std::atoi(argv[1]));
    } else {
        tests(device.Get());
        std::puts("surface tests passed");
    }
}
