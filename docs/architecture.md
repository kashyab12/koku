# One authorized window per binding

The parent chooses a device and authorizes a target. It owns account selection,
approval, cancellation and recovery after disconnect. The worker receives a
trusted adapter path and private pipes. A model must never choose the library.
The current prototype does not install itself into Mako Control.

| Boundary | Owns | Contract |
|---|---|---|
| Parent to worker | Process lifetime, target selection and budgets | [v1 requests and receipts](../engine/README.md) |
| Worker to bridge | Command validation, sequencing and verification | [Private C declarations](../engine/bridge.h) |
| Bridge to native adapter | Per-window observation, capture and input | [Draft C ABI](../include/md_driver.h) |
| Pixel producer to graphics | Optional comparison of two authorized frames | [C++ spans and tile map](../graphics/diff.hpp) |

## Costs follow the request

Load one adapter for one OS. Use an observation generation with an exact
window binding. Use a targeted probe when only one field matters. Request a
tree for discovery. Request pixels when the task actually requires them.
A frame allocation can be reused within a binding. Growth replaces the old
mapping without copying it. Close unmaps that memory and invalidates the
binding. A worker can outlive a binding. The parent must retire the process
when the authorization scope ends.

Graphics is an independent library. Building or running the worker does
not create a graphics workspace. An application that owns validated BGRA
frames can use the CPU comparator directly. A producer that can fill both
Metal buffers without staging copies can reuse an explicit workspace.
The [Vulkan adapter](../graphics/vulkan/diff.hpp) keeps an uploaded pair on one device.
It waits on a fence, so keep it off the input thread. Dense changes can
make CPU comparison faster because it stops at the first difference per tile.
Measure the whole transfer path before enabling an accelerator. A changed
tile is a hint for what to inspect. It cannot prove the expected operation
completed. The v1 pipe still transfers complete frames.

## Correctness before caching

A fresh generation does not guarantee stable identity across replacement.
Coalescing and late notifications can hide changes. Keep live checks for
ownership, ambiguity, modality and action support. Discarding an inconsistent
read before sending is safe. Repeating a send after an unknown outcome can
duplicate an effect. The worker reports a verified prefix and blocks further
sends after uncertainty. Reconcile against application state before deciding
what remains. A parent supervising a blocked OS call must also handle the
possibility that input was delivered before the process exited.

## How to decide whether a change wins

First run [protocol tests](../engine/) and negative controls. Then use
[upstream smoke scenarios](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/conformance/README.md) and the native platform
fixtures. Separate unchanged upstream checks from adaptations. Use both
driver orders and preserve unsuccessful runs. Count refused actions and
unavailable features before comparing matched timings. Compare CPU time
for the whole request, idle and peak memory, transferred bytes and installed
size with matching dependencies. Do not infer installed size from a single
executable or total CPU from one helper. The [local reports](https://github.com/kashyab12/mako-cu/blob/ff4d5ca13e71f422ec87017e15b8aed6fcec829e/local/README.md)
describe which parts of each path were measured.
