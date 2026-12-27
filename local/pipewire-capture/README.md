# Private PipeWire frame ingestion

Optional Linux C++20 correctness experiment. Run only in a disposable Linux environment.
The program starts an in-process PipeWire core with a dummy driver, connects to itself,
and links the two generated stream ports by registry ID. No desktop source, session
manager, portal, external node argument, worker, command or default backend is involved.

## Reproduce

In a disposable Debian trixie environment with this directory as the working directory,
install g++, pkg-config, libpipewire-0.3-dev, pipewire, pipewire-bin, libdrm-dev,
libvulkan-dev, mesa-vulkan-drivers and vulkan-validationlayers. Run

```sh
VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json \
 VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation sh test.sh
```

The script requires a working Vulkan ICD for the first pass, forces a missing ICD
for the second and tries a generated DMA stream last. It uses a temporary runtime
directory. A missing or inaccessible system DMA heap skips the last pass (77).
For a hardware test on a disposable machine already equipped with a compatible ICD
and system heap, omit VK_DRIVER_FILES. Check the device type and require
`storage=DMA` with `verified=16 Vulkan=16 CPU=0` for an import pass.
A CPU fallback on DMA proves only CPU handling. The executable prints both counts.
For safety, keep the external process deadline even when running individual checks.

## Boundary

* One non-realtime loop owns both streams and one Vulkan context. Only its generated
  producer allocates storage. Each allocation is 65536 bytes with a 16-byte chunk
  offset and 544-byte pitch for 127 × 63 BGRA8 pixels. The producer encodes a
  strictly increasing sequence in blue, x in green and y in red, with opaque alpha.
  The consumer checks all 32,004 packed bytes per observation before requeue.
  The producer can be ahead when the verifier exits.
* `experiment::ingest` consumes borrowed SPA format and buffer references synchronously.
  It returns owned packed bytes, width, height and stride with the Vulkan result.
  The fixture sets Frame.sequence from the producer pattern and verifies freshness
  in consume(). After verification, a router can borrow the equivalent of
  `Size{f.width, f.height}` and `Frame{f.bgra, f.stride}` while the owner lives.
  No router dependency. This sequence has no meaning outside this fixture.
* Accept only progressive BGRA8 and one readable plane with validated row bounds,
  zero map offset and at most PipeWire Busy metadata. Reject negative pitch,
  wrapped chunks, non-linear or implicit DMA modifiers, extra planes and explicit
  sync metadata. A linear system heap buffer is a raw transfer buffer. Arbitrary
  compositor images and DMA exporters are outside this contract.
* MemFd stages through a coherent Vulkan source. DMA requires completed producer
  CPU writes (START/END), implicit writer readiness, checked allocation size,
  Vulkan 1.1 transfer support, external FD, DMA-BUF and foreign queue extensions,
  importable compatible buffer properties and a matching memory type. Only a
  duplicate FD transfers to Vulkan on successful dedicated allocation. Foreign
  acquire and release surround the row copies. A host barrier and fence precede
  readback and requeue. The sink never owns the source FD.
* Unavailable Vulkan or a pre-submit setup failure retires Vulkan. CPU reads
  bounded rows with pread or maps linear DMA inside a READ sync pair. Invalid
  storage or synchronization aborts the fixture. Submission or completion failure
  aborts without requeue or replay. If even device idle is uncertain the process
  exits immediately. Fence waits can block. Buffers are allocated per observation
  and read back in full. This is a transfer proof with no speed claim.

## Local result

Debian trixie arm64, GCC 14.2, PipeWire 1.4.2, Vulkan headers 1.4.309.
The private stream verified 16/16 MemFd observations through Mesa software Vulkan
(device type CPU) and 16/16 through forced CPU fallback. No validation layer
diagnostics observed. The layout checks rejected 18 malformed inputs and checked
padding, FD lifetime, linear metadata and failure of a DMA sync on a MemFd.
AddressSanitizer and UndefinedBehaviorSanitizer passed the layout and software
stream checks. No DRM device or DMA heap was available. Hardware import, DMA
stream negotiation and successful DMA CPU sync remain unverified. No paired
agent task, performance gate or production integration was run.
