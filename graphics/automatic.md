# Automatic packed comparison

Link `Koku::graphics`. Keep one comparator on each stream's worker.

```cpp
#include <automatic.hpp>
#include <vector>

md::graphics::Automatic frames;
std::vector<std::uint32_t> map;

// For each pair of packed BGRA8 frames
map.resize(size.tiles());
auto result = frames.compare(size, before, after, map);
if (result != md::graphics::Result::invalid) consume(map);
```

Every pair stands alone. Supply exactly four bytes per pixel, including
alpha, in each input. Keep both stable and the output separate until return.
A 1 marks a changed 32×32 tile in row-major order. Extra map words stay
untouched. For padded images use the stride-aware free `compare` function.

Construction does no device work. Images below 1,048,576 pixels and the
first three comparisons at each new size run on CPU. For larger streams the
router samples CPU and hardware, including both uploads and map return.
It learns separately for sparse and dense changes and periodically checks
again. A CPU-only build uses the same API.

On Metal the fourth eligible call starts one shared setup job. It prepares
a temporary 1×1 workspace to compile the pipeline without borrowing any
frames. Comparisons continue on CPU until setup succeeds. A failed setup
keeps all these streams on CPU. Cancelling or destroying a stream never
waits for shared setup. Library shutdown joins the job, so short processes
can still pay for compilation at exit. The first accelerated call still
allocates its own buffers and waits for dispatch. Vulkan can still block
on device setup and compilation. There is no latency guarantee.

Streams share up to four GPU workspaces and 256 MiB of counted buffers
per linked library instance. This excludes driver overhead and CPU storage.
When admission fails, CPU handles the pair and at least the next 32 visits
at that size. The budget caches device startup failures. A dispatch failure
returns a complete CPU map with `fallback` and retires acceleration for that
comparator, even after resizing. Resizing releases the prior workspace and
resets timing history. Invalid input leaves the map and history untouched.

Pass a stop token as a fifth argument for cooperative cancellation. A stop
observed before publication returns `invalid` and ends the stream. Only a
stop request may race the worker. Call `cancel()` on the owner to release
resources and end the stream, or destroy the comparator.
