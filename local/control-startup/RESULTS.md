# Isolated control startup

Darwin 25.6.0 arm64, Node 24.19.0, Mako 01f23de51c6ced80ea18bddb19f6b7f460e8b10e. Driver repository reference a362ea86f33148873ab6cc39dff3f610a619cbc1. See [method, exclusions and source map](README.md).

A new session took a median **395 ms** to list one synthetic window through JS, then **7.6 ms** to repeat. Even a constant in another fresh session took **431 ms**. The first case spent **255 ms** from returning from fork to hearing loaded, then **109 ms** from ready to seeing the task lease at the fixture. These intervals vary substantially. The native driver did no work here. An engine rewrite alone leaves meaningful startup costs in this integration.

A loaded spare moved work earlier. The first result then took **115 ms**, with **82 MiB RSS** already resident for the spare. A typed call still started the child and took **260 ms** on a fresh binding. JS added another first-use cost when requested afterward. Repeated CLI exec took **320 ms** even with the task warm. The adapter with SDK preloaded repeated in **6.5 ms** in memory. These are different entry points, never a predicted speedup for production.

## What to try first

1. Offer a tiny typed client for list, inspect and act over an authenticated host-owned endpoint. Keep grants, target ownership, journals, stale-ref checks, cancellation and uncertain-outcome reporting at that boundary. Test servicing bounded typed commands without a per-binding JS child. Start the isolated process and program thread only for scripts. Preserve one session when switching surfaces.
2. Keep the existing shared daemon and lease model. Separate browser, AX, input and capture capabilities so a browser call or constant does not request a native grant, and a window list does not trigger capture. Evaluate deferring capture against the first actual screenshot. Prefer explicit readiness notification from the owned child with endpoint authentication over interval polling. Preserve per-call concurrency and process death cleanup.
3. For repeated shell use, measure a small persistent client or thin native launcher against Node CLI exec. Retain build compatibility checks using verified immutable build identities where available. Do not pool used JS contexts across bindings. Gate speculative workers on actual demand and memory pressure. Recheck with private memory and idle CPU before choosing a spare policy.
4. Measure launch through first usable observation with isolated real engines, identical permissions and fixtures. Record simulator setup, handshake, executable settlement, driver-ready, permission state, first AX and capture separately. Include denied access and idle resource costs. Compare Rust and Zig behind the same narrow versioned C ABI with opaque handles, explicit buffer ownership and a private IPC adapter. Neither language removes JavaScript process startup, session setup or platform authorization. Choose based on measured backend work, maintainability and integration costs.

9 trials. Times in ms except RSS.

| Stage | Min | Median | Max |
|---|---:|---:|---:|
| launch imports | 53.34 | 80.76 | 520.18 |
| host adapter imports | 30.59 | 75.21 | 270.87 |
| pool build hash | 10.50 | 19.90 | 145.70 |
| launch A | 3.15 | 15.06 | 203.14 |
| A request to fork return | 6.71 | 12.44 | 73.93 |
| A fork return to loaded | 118.87 | 254.73 | 540.68 |
| A loaded to ready | 4.80 | 6.34 | 132.03 |
| A ready to lease request at stub | 83.37 | 108.71 | 550.18 |
| A lease to task read at stub | 3.05 | 3.63 | 13.22 |
| A read at stub to result | 8.44 | 9.42 | 170.43 |
| A grant (overlap) | 1.99 | 3.42 | 60.05 |
| A grant start to warm capture request (overlap) | 10.96 | 30.46 | 181.55 |
| B spare fork return to loaded | 141.27 | 296.28 | 518.21 |
| D MCP import | 0.92 | 1.28 | 3.39 |
| D MCP request callback | 388.10 | 458.02 | 596.56 |
| E CLI start to fork return | 399.74 | 456.31 | 791.19 |
| first | 278.77 | 394.53 | 1311.79 |
| repeat | 5.68 | 7.58 | 49.90 |
| fromSpare | 88.93 | 115.46 | 222.25 |
| secondRepeat | 3.99 | 5.28 | 17.96 |
| pure | 261.09 | 430.96 | 578.43 |
| pureRepeat | 2.37 | 3.31 | 35.78 |
| afterPure | 10.67 | 20.44 | 51.48 |
| afterPureRepeat | 2.82 | 6.27 | 30.04 |
| reset | 1.73 | 2.87 | 16.16 |
| resetCell | 65.59 | 79.37 | 336.05 |
| sdk | 106.17 | 217.51 | 465.24 |
| adapter | 394.80 | 478.01 | 615.22 |
| adapterRepeat | 3.97 | 6.53 | 120.97 |
| cli | 826.02 | 892.90 | 1961.82 |
| cliRepeat | 174.80 | 320.38 | 488.04 |
| typed | 165.61 | 260.16 | 736.27 |
| typedRepeat | 1.97 | 3.95 | 9.76 |
| jsAfterTyped | 77.10 | 147.57 | 266.95 |
| active RSS MiB | 108.48 | 110.22 | 111.47 |
| spare RSS MiB | 81.84 | 82.38 | 82.77 |
| typed RSS MiB | 83.64 | 84.45 | 85.33 |
