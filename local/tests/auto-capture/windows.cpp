#include "capture_windows.hpp"

using namespace md::graphics;
static_assert(requires(IDXGISwapChain* sc, windows::Source src, Size size) {
    windows::open(sc, src, 0, 0, size);
    windows::open(sc, src, 0, 0, size, false);
    routing::open_windows(sc, src, 0, 0, size);
    routing::open_windows(sc, src, 0, 0, size, true);
});
