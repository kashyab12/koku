# Native SDK

The root CMake build is optional. Existing platform builds remain independent.
From a committed checkout, export the runtime source list to a fresh directory.

```sh
sh packaging/native.sh > mako-cu.tar
mkdir consumer
tar xf mako-cu.tar -C consumer
cd consumer
cmake -S mako-cu -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
```

The extracted tree builds without Git, Python, fixtures or benchmarks. Use
CMake 3.20+, a C11 compiler and a C++20 standard library. Build out of tree.
The default builds a worker, the current platform adapter and a static CPU
graphics library. To embed just the headers and CPU comparison, configure
with `-DMAKO_CU_WORKER=OFF -DMAKO_CU_ADAPTER=OFF`.

## Embed in a C++ application

Save this as `consumer/CMakeLists.txt`.

```cmake
cmake_minimum_required(VERSION 3.20)
project(example LANGUAGES C CXX)
add_subdirectory(mako-cu)
add_executable(example main.cpp)
target_link_libraries(example PRIVATE Mako::client Mako::graphics)
```

Save this as `consumer/main.cpp`.

```cpp
#include "client.hpp"
#include "diff.hpp"

int main() {
    const std::uint8_t a[4]{}, b[4]{0, 0, 0, 255};
    std::uint32_t map[1]{};
    auto result = md::graphics::compare({1, 1}, {a, 4}, {b, 4}, map);
    return result == md::graphics::Result::cpu && map[0] == 1 ? 0 : 1;
}
```

From `consumer`, run `cmake -S . -B out && cmake --build out`. Run
`./out/example` (or the executable in the generator's configuration folder).
Exit zero means the CPU detected the changed alpha byte.

- `Mako::client` exposes the header-only codec and, on macOS and Linux,
  `pipes.hpp`. Own one private pipe pair per trusted worker. Keep diagnostics
  separate, close unused descriptors and reap the process.
- Use `$<TARGET_FILE:Mako::worker>` and `$<TARGET_FILE:Mako::adapter>`
  in CMake commands to locate the executable and shared library. Pass the
  absolute trusted adapter path in the child's `MD_ADAPTER` environment.
  Use commands 1–7 only. The bundled adapters have no exact binding.
- `Mako::graphics` always provides CPU comparison. GPU builds add factories.
  The caller requests a workspace explicitly, retains original frames and
  uses CPU comparison if acceleration is unavailable. Linking does not start
  capture, grant access or change worker routing.

## Platform options

- macOS uses Apple Clang and the macOS SDK. Target macOS 14.4 or newer
  for the complete build. Add `-DMAKO_CU_METAL=ON` for packed frames,
  Core Video surfaces and ScreenCaptureKit streaming. Use Objective-C++20
  and ARC when consuming the stream interface.
- Linux adapter development packages must provide pkg-config modules
  `atspi-2 gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms`.
- Windows uses the existing adapter project with its test targets disabled.
  Use a Clang toolchain supporting GNU C extensions for the worker and a
  recent Windows SDK for UI Automation and Direct3D 11.
- Linux and Windows accept `-DMAKO_CU_VULKAN=ON`. Supply Vulkan headers and
  glslangValidator or glslang on PATH (or set VULKAN_SDK). CMake generates
  SPIR-V headers in the build directory for packed frames and, on Windows,
  D3D11 surfaces. The Vulkan loader is resolved at runtime.
  Add `-DMAKO_CU_STREAM=ON` for X11 (also needs xcb-damage and xcb-composite)
  or Windows Graphics Capture (needs C++/WinRT).

Run `sh local/tests/sdk-consumer.sh` from the checkout with a private
`MAKO_THREAD_SCRATCH_DIR` to check the committed export against the example.
Pass the platform options above to test a GPU build.

## Cooperative spreadsheet access

On Linux, set `-DMAKO_CU_CALC=ON` and link `Mako::calc` to use the
[LibreOffice component](../components/calc/README.md) with a private UNO pipe.
The worker does not link this component. The caller owns workbook selection,
authorization and independent persistence checks.
