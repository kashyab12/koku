# Automatic capture regression checks

See [automatic window comparison](../../../graphics/README.md#automatic-window-comparison).

Run from the source root with assertions enabled. The Windows header
check compiles on any C++20 host. The macOS test uses generated buffers
and a null window. The Linux test creates a generated window on a private
Xvfb server. Run Linux checks only in a disconnected disposable guest
without host display sockets. They need XCB Composite and Damage, Xvfb,
xauth, glslangValidator and Vulkan headers.

```sh
sh local/tests/auto-capture/run.sh
```

The first Linux binary injects setup and partial dispatch failures. The
second links the real Vulkan implementation with drivers disabled. Neither
requires a physical GPU. The Windows header check covers call signatures
only. It does not exercise D3D11 or Windows Graphics Capture.
