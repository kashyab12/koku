# Standalone generated checks

See [automatic frame comparison](../../../graphics/automatic.md) for usage.

From the repository root, use a disposable output directory in `$tmp`.

```sh
set -- -std=c++20 -O3 -Igraphics graphics/automatic.cpp graphics/diff.cpp
clang++ "$@" local/tests/automatic/test.cpp -o "$tmp/cpu"
"$tmp/cpu" cpu
clang++ "$@" -DKOKU_HAS_VULKAN=1 local/tests/automatic/failure.cpp -o "$tmp/failure"
"$tmp/failure"
# Scripted Metal startup, including a blocked setup at exit
clang++ "$@" -pthread -DKOKU_HAS_METAL=1 local/tests/automatic/startup.cpp -o "$tmp/startup"
for mode in cold ready fail throw exit; do "$tmp/startup" "$mode" || exit 1; done
# On a Metal Mac
clang++ "$@" -DKOKU_HAS_METAL=1 -fobjc-arc graphics/metal.mm -framework Foundation -framework Metal local/tests/automatic/test.cpp -o "$tmp/metal"
"$tmp/metal" gpu
```

The failure test substitutes a scripted session. For a hardware Vulkan
check link test.cpp to the Vulkan-enabled library and run with argument
`gpu`. The optional argument asserts whether any sample accelerated.
Timings are per-call wall times. They include allocation on the
first GPU call and exclude generation and reference comparison. Metal setup
overlaps CPU comparisons. A short run may finish before Metal becomes ready. Counts vary with load.
