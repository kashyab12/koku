# Koku Intel Vulkan verification

Use a known physical Intel GPU, a trusted Vulkan ICD and no device simulation
layers. This checks packed BGRA comparisons only. It does not measure speed,
capture, zero-copy behavior or physical memory topology.

Build with CMake 3.20+, C++20, Vulkan headers and glslangValidator or glslang
on PATH. Point KOKU_ROOT at the source root or extracted native SDK containing
graphics/. The verifier can be copied out separately.

```sh
cmake -S local/tests/intel-graphics-check -B build-intel -DKOKU_ROOT="$PWD" -DCMAKE_BUILD_TYPE=Release
cmake --build build-intel --config Release
./build-intel/intel_check
```

For a Visual Studio generator use build-intel/Release/intel_check.exe.
Keep the SDK revision, driver version, platform, stdout and exit status.
The default accepts only Vulkan integrated or discrete devices (types 1 or 2)
with vendor 0x8086. Check every selected line on multi-GPU systems. The driver
supplies identity data, which cannot attest to physical hardware. Run with
`--software` separately to accept only CPU Vulkan devices (type 4).

- 0 means all 120 maps passed for the printed target. Software never qualifies as Intel.
- 77 means initial enumeration succeeded without a matching device.
- 1 means failure, including loader, enumeration, initialization or comparison errors.
- 2 means invalid arguments.

CMake instruments a private copy of the SDK Vulkan source in the build directory.
Review the four hook sites when updating the SDK. The first pass uses normal
allocation. The second bypasses the mapped input attempt to exercise both staging
buffers. Each set bit in staged_mask identifies a staged input. A device without
mapped inputs can pass with mapped coverage explicitly skipped. Require three
mapped and three staged pairs to claim full coverage of both paths.

Each pass tests 1×1, 257×129 and 1920×1080. Deterministic changes include
identical frames, corners, alpha, scattered pixels and whole-frame inversions.
Each size checks two uploads, eight rolling advances and ten resident rereads
against the SDK CPU comparison, with short maps and guard words. The verifier
calls the stream directly so CPU fallback cannot hide a dispatch failure.
