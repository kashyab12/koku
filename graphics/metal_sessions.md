# Sharing Metal setup across packed streams

Build with the SDK's Metal option and include `metal_sessions.hpp`. One
`MetalBudget` shares the device pipeline across its sessions. Make a session
per stream, serialize its calls on a worker and destroy it on a target or
generation change. Construction touches no GPU. Optional `prepare(size)`
moves first use onto that worker ahead of the first pair.

```cpp
md::graphics::MetalBudget budget({3, 64u << 20});
md::graphics::MetalSession stream(budget);
// Supply two stable packed BGRA8 spans and a disjoint map.
auto path = stream.compare(size, before, after, map, stop);
```

The two caps count live workspaces and their retained Metal buffer bytes.
Admission checks payload and device size estimates, then verifies actual
allocated sizes under the same lock. An oversized candidate is discarded.
Transient allocation, pipeline, queue, allocator overhead, CPU scratch
(one high-water tile map per stream) and caller memory are outside the byte
cap. Inspect `budget.usage()` for retained counts. The pipeline lives until
the last budget handle and session are gone. No idle frame pool persists.
A resize releases the old pair before admission, even for equal pixel counts.

Under pressure `compare` uses CPU and can try admission on a later pair.
It copies both inputs when admitted. Prefer the free CPU comparison for
host frames unless measurements justify copying. A failed pipeline stays
unavailable for that budget. Allocation failure retires that session's GPU
path. Dispatch failure uses the existing workspace's CPU fallback once,
releases the pair and keeps subsequent comparisons on CPU.

For a producer that can write packed pixels directly, use
`stream.produce(size, map, fill, stop)`. A synchronous noexcept callback
`bool fill(std::span<std::uint8_t> a, std::span<std::uint8_t> b)` must
overwrite both spans completely, never retain them or reenter the session.
No workspace means invalid without calling fill. Use prepare before choosing
a producer if availability matters. A false return terminates the session.
Never repeat an action based on an invalid result.

Only the stop source may be signalled concurrently. A stop observed before
publication or an owner call to cancel ends the session and frees its buffers.
Submitted GPU work must finish first and may block indefinitely. Check
cancellation and freshness again before consuming a result. Invalid results
leave the output untouched. No default route, surface capture or Vulkan
behavior changes.

Run `sh local/tests/metal-sessions/run.sh` on a unified-memory Mac. The
test uses generated pixels and requires actual acceleration. First prepare
includes device and pipeline setup and excludes first dispatch. The second
adds a private queue and buffers. The third reuses an existing workspace.
