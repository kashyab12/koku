# Packed Vulkan sessions

Build Koku::graphics with MAKO_CU_VULKAN enabled and include
`vulkan/sessions.hpp`. Pass one budget or its copies to all streams that
share the host limit. Independent budgets and standalone factories are
independent devices and limits. Nothing selects sessions by default.

```cpp
using namespace md::graphics;
VulkanBudget host({3, 64u << 20});
VulkanSession stream(host);
auto first = stream.compare(size, a, b, map, stop);
if (first != Result::invalid) {
    auto following = stream.advance(size, b, c, map, stop);
    // Check following and freshness before consuming map.
}
```

Keep both originals stable through each synchronous call. Inputs are
packed BGRA8. Output is a disjoint map of at least size.tiles() words.
Use compare for independent pairs. Advance can upload just the new image.
The caller guarantees its previous image equals the last successful new
image. The session does not check that content. With no resident history
it uploads both. Changing either dimension drops the old workspace before
admission. Start a new session when the source or generation changes.

Construction touches no Vulkan API. An optional prepare(size) on the owner
worker pays setup ahead of time. A budget keeps its loader, device, queue
and pipeline through the last handle or session. Submissions serialize on
one queue. Each session owns its mappings, descriptors, command pool, fence
and history. No idle workspace is pooled.

usage() reports live workspaces and their dedicated Vulkan memory allocation
sizes for both inputs, any staging buffers and the result, including device
padding. Admission checks each allocation against remaining bytes and the
device allocation count before allocating. Driver overhead, device and
pipeline state, command resources, caller storage and a high-water CPU tile
map per session are outside the limit. This is not a process memory cap.

Pressure returns cpu for valid comparisons and allows later admission.
Failed device setup disables Vulkan for that budget. Workspace creation
failure retires that session to CPU. Dispatch or upload failure releases
the workspace, reports fallback using the supplied originals and keeps
future comparisons on CPU. Device loss can affect all siblings. Recreate
the budget to retry setup.

Serialize calls and destruction per session. Only signal a stop token
concurrently. An owner cancel or an observed stop permanently ends the
session. Invalid inputs and cancellation release buffers and leave output
untouched. Stop is checked before publishing. Submitted work can still
block indefinitely. Check freshness and stop again before use.

For generated tests run `sh local/tests/vulkan-sessions/run.sh` on Linux
with glslangValidator, Vulkan headers and only Mesa lavapipe exposed
(single memory type). The fault executable uses GNU linker wrapping.
Software Vulkan exercises correctness. Measure against direct CPU
comparison on the actual host before selecting a path.
