# Physical GPU checks

These opt-in checks use generated pixels. They do not change the driver or
require a running agent. Use an empty external build directory and CMake
3.20+, C++20, Vulkan headers, a Vulkan loader and glslangValidator.

```sh
cmake -S local/gpu-devices -B "$BUILD" -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD" --config Release
ctest --test-dir "$BUILD" -C Release -V
```

Run gpu_check nvidia or gpu_check intel directly to require a particular
target. CTest treats exit 77 as skipped. A missing loader, failed inventory,
ambiguous matching adapters or a failure to initialize a matching GPU fails
the test. Only successful enumeration with no matching integrated or discrete
GPU can skip. Invalid arguments exit 2. Inspect individual results even if
CTest exits successfully.

The build observes the driver's own Vulkan enumeration and checks the physical
handle immediately before device creation in a generated translation unit.
It requires a unique match, the requested vendor and a hardware type. This
trusts the installed Vulkan implementation and cannot attest physical
hardware against spoofing. The check uses resident and advance directly,
without CPU fallback. It verifies 48 maps against a byte oracle, including
alpha, odd edges, sparse, dense and identical frames, plus a short map and
a guard word. The generated probes depend on the source at ac4e052.
Review insertion points when updating that source.

## Optional AMD router pilot

Requires the capture router included in ac4e052.
Use x64 Visual Studio 2022 Build Tools and Windows SDK with C++/WinRT.
In PowerShell from the driver root, with BUILD set to a fresh external path:

```powershell
cmake -S local/gpu-devices -B $env:BUILD -A x64 -DAMD_ROUTER=ON
cmake --build $env:BUILD --config Release
Push-Location $env:BUILD
try {
    & .\Release\amd_router.exe
    if ($LASTEXITCODE -eq 77) { Write-Output 'SKIP default DXGI adapter is not AMD' }
    elseif ($LASTEXITCODE) { throw 'AMD router test failed' }
} finally { Pop-Location }
```

The fixture runs on its own unswitched desktop. It accepts no external target.
It probes WGC on its own window and reads its own DXGI back buffer. It writes
fixture.bmp from the generated pixels after comparing a full GPU readback.
It never uses desktop duplication. The DXGI hardware adapter must be AMD.
Vulkan must match its LUID and node, report AMD hardware and complete at
least one timed full-frame comparison in each adaptive round. The build
instruments the existing fixture only in the build directory. Both paths
use the router wrapper. The CPU control disables acceleration.

The Windows run used Vulkan-Headers 1.3.296 via -DVK_INCLUDE and
-DSHADER_DIR pointing at headers tiles_spv.h and surface_spv.h. These
define const uint32_t tiles_spv[] and surface_spv[] from @webgpu/glslang
0.0.15 compileGLSL in compute mode on graphics/vulkan/diff.comp and
surface.comp respectively. The default SDK shader build was untested.

## Windows pilot on 2026-12-27

The pilot used 7f13555 with the capture-router changes. Every driver source,
header, shader and fixture used in the build matched ac4e052 byte for byte.

[Raw output](windows.txt) from one shared Windows host with Radeon RX 9070 XT.
NVIDIA and Intel skipped after enumeration. Neither positive path was tested.
The software argument exited 2. WGC reported 0×0 and open failed. Present
reported occlusion. No WGC frames or visible desktop were tested.

Four rounds reverse order on alternate rounds. Each mode uses the same
sequence of 106 generated frames per round. Six warm frames include the
initial baseline. All 1,600 timed maps passed independent coordinate checks
with a sentinel, with zero timed failures. The fixture also checks stale
stamps, short output, cancellation, resize and destruction.

| Size | Mode | Median round p50 / p95 µs | GPU calls / 400 timed | Median stream setup µs | Median batch CPU ms |
| --- | --- | ---: | ---: | ---: | ---: |
| 3840×2160 | CPU | 9820.20 / 12069.05 | 0 | 305.85 | 1484.38 |
| 3840×2160 | Adaptive | 979.35 / 1475.05 | 396 | 44762.00 | 679.69 |
| 257×129 | CPU | 425.85 / 745.15 | 0 | 240.20 | 671.88 |
| 257×129 | Adaptive | 414.85 / 716.85 | 28 | 42918.70 | 539.06 |

Read latency starts after the fixture upload fence and ends at publication.
Batch process CPU includes painting, waiting, verification and warmup.
Peak process working set reached 881,143,808 bytes across modes. Logical
BGRA payloads are 33,177,600 and 132,612 bytes per frame. Traffic across
the bus and dedicated GPU memory were not measured. Setup excludes process
startup. Adaptive setup is expensive, especially for a small crop, and the
first cropped CPU round had a 19.54 ms p95. This pilot compares two paths
inside the same fixture. No comparable CUA task, sustained performance gate
or application speedup was established.
