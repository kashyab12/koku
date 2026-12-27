inject("#include <dwmapi.h>" [=[
#include <dwmapi.h>
#include <psapi.h>
#include <cstdint>
#include <cstdlib>
static unsigned long long cpu() {
    FILETIME c{}, e{}, k{}, u{};
    if (!GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u)) std::exit(1);
    auto ticks = [](FILETIME t) { return (uint64_t(t.dwHighDateTime) << 32) | t.dwLowDateTime; };
    return ticks(k) + ticks(u);
}]=])
inject("com_ptr<ID3D11Texture2D> target;" [=[
    auto dx = dev.as<IDXGIDevice>();
    com_ptr<IDXGIAdapter> adapter;
    CHECK(SUCCEEDED(dx->GetAdapter(adapter.put())));
    DXGI_ADAPTER_DESC info{};
    CHECK(SUCCEEDED(adapter->GetDesc(&info)));
    printf("DXGI vendor=%04x model=%ls\n", info.VendorId, info.Description);
    if (info.VendorId != 0x1002) std::exit(77);
    com_ptr<ID3D11Texture2D> target;]=])
inject("auto stream = open(sc, back, crop" [=[
            n = 32;
            auto setup = std::chrono::steady_clock::now();
            auto stream = routing::open_windows(sc, back, crop]=])
inject("Size size = stream->size();" [=[
            double setupUs = std::chrono::duration<double, std::micro>(
                std::chrono::steady_clock::now() - setup).count();
            auto startCpu = cpu();
            Size size = stream->size();]=])
inject("auto result = stream->next(n, map);" [=[
                auto reading = stream->read({n-1, n}, map);]=])
inject("CHECK(result == Status::cpu || (accel && result == Status::vulkan));" [=[
                CHECK(reading.stamp == n);
                if (i == -6) {
                    CHECK(reading.state == routing::State::initial);
                    CHECK(map == std::vector<uint32_t>(size.tiles()+1, 42));
                    present();
                    continue;
                }
                CHECK(reading.state == routing::State::compared);
                CHECK(reading.path == Result::cpu || (accel && reading.path == Result::accelerated));]=])
inject("gpu += result == Status::vulkan;" "gpu += reading.path == Result::accelerated;")
inject("std::sort(samples.begin(), samples.end());" [=[
            auto elapsedCpu = cpu() - startCpu;
            PROCESS_MEMORY_COUNTERS pm{sizeof pm};
            CHECK(GetProcessMemoryInfo(GetCurrentProcess(), &pm, sizeof pm));
            printf("setup_us=%.2f batch_cpu_us=%.1f peak_ws=%llu bgra_bytes=%llu ",
                   setupUs, elapsedCpu / 10., (unsigned long long)pm.PeakWorkingSetSize,
                   4ull * size.width * size.height);
            std::sort(samples.begin(), samples.end());]=])
inject("samples[49], samples[94]);" [=[samples[49], samples[94]);
            if (accel && !crop) CHECK(gpu > 0);]=])
