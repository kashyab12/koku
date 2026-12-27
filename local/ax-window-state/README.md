# Fresh multi-value AX checks with per-window state

Pilot on macOS 26.6.2 arm64, driver base 7f13555. Dedicated readers only. No action, capture, engine, general exact binding, public ABI or default-mode change.

## What the graph buys

The previous pin could accept a [silent duplicate](../mac-verified-cost/README.md). Its speed depended on skipping siblings. The new graph keeps AX identities, ordered edges and a selector-to-identity index for the current plan. It never treats a cached match as unique. A generation-bracketed walk reconciles all membership, including children of former leaves, and resolves exact names once for all predicates. A duplicate fails even when both values are correct. A replacement fails stale. AX identity equality cannot distinguish a provider recycling the same identity.

Events coalesce in a bounded set under the generation lock. The serialized reader consumes it, marking descendants during breadth-first traversal. It rewrites dirty vectors and silently changed edges, reuses equal clean vectors and prunes detached nodes. An unknown source or overflow forces root invalidation. A failed scan discards edges and retains prior identity pins. For example, in the first settled warm sparse SwiftUI 96 check, 110 of 111 edge vectors were reused. In the dense case 15 were reused. These counts include leaves. **Every node still gets a fresh metadata request**. Edge reuse alone offers no demonstrated AX round-trip savings.

The savings come from sharing that walk across up to 64 same-role predicates and skipping unrelated values and capability checks. Unnamed static text still needs AXValue for name resolution. Each selected control gets fresh role, subrole, name and window checks before a separate value read. The named ledger needs four value reads after discovery. No AX snapshot is atomic. Notification silence cannot establish absence of a change after a node was inspected.

The existing MD_AX_INCREMENTAL=1 md_probe uses a singleton plan. The private [reader](Reader.m) compiles the same implementation directly to exercise four predicates over a fixture pipe. The four-way timings do not describe a deployed worker API. The worker retains its indexed RUN refusal. Preconditions, dispatch and postcondition paths were left alone.

## Evidence

[Immediate](immediate.csv) and [settled](settled.csv) use the [verified ledger methodology](../mac-verified-cost/README.md) with one session per case. Warm pairs reverse arm order on each round after an initial seeded shuffle. Each attempt has its own reset and seeded update. All four arms verify exact first, midpoint, penultimate and final amounts. A separate fixture pipe checks every model amount, seed marker, window identity, safety and zero deliveries even on a failed read. TREE and CUA additionally check field and group coverage. Probes and plan only ask the four questions. The 320-field grid has 40 groups and includes controls beyond the visible area. The hierarchy is static. Virtualization remains untested.

The fresh batch uses TREE without capabilities. Probes use four fresh default worker calls. Compact uses CUA 0.86.1-nightly.20261225.51723782266 with archive SHA256 d70c5ecccaa7e9a51b8410fba67b3a36842373b70c84b6d6440ebbe73cec14d5 verified before extraction, executable version checked per session, AX only. Its output has different semantics and reports elements_complete=false even on matched smaller tasks. Partial snapshots count as failures. No retries.

Settled warm p50/p95 milliseconds, nearest rank, 20 attempts per cell, including parsing and independent audit. The common 16 ms event gap and startup are outside timing. The gap is only a preparation condition. Including settlement gives 38.70/41.84 ms for SwiftUI 96 dense plan and 46.48/49.21 for batch. All 168 settled attempts per native arm passed including first reads. Compact passed 126/168. All 42 large snapshots failed the completeness check.

| Toolkit and change | Plan | Fresh batch | Four probes | Compact |
|---|---:|---:|---:|---:|
| AppKit 8 dense | 2.01/2.35 | 1.90/2.35 | 4.40/5.09 | 5.87/8.73 |
| AppKit 96 dense | 7.04/8.85 | 9.34/11.34 | 22.43/26.43 | 20.98/24.01 |
| AppKit 96 sparse | 6.26/6.92 | 8.53/9.28 | 21.81/23.86 | 19.93/23.52 |
| AppKit 320 sparse | 18.21/22.11 | 26.08/30.40 | 65.29/91.62 | partial |
| SwiftUI 8 dense | 4.11/4.86 | 3.76/4.79 | 9.99/13.56 | 7.74/8.64 |
| SwiftUI 96 dense | 17.59/19.63 | 24.83/27.35 | 62.14/64.96 | 35.23/36.95 |
| SwiftUI 96 sparse | 17.16/20.83 | 23.41/29.64 | 62.98/71.15 | 33.52/39.26 |
| SwiftUI 320 sparse | 53.00/63.03 | 74.78/90.22 | 200.27/227.97 | partial |

Plan lost to batch on both small cases. On larger cases the ratio of settled medians was 1.33–1.43× against batch. Shared host, one session, small tails and different transports limit conclusions. No sustained 10× evidence.

Immediate results include one first and eight warm attempts per case. All AppKit native reads passed. On SwiftUI dense **all 16 warm attempts per native arm went stale**, including the plan. Counting first reads, plan and batch each lost 17/18 and probes lost 18/18. Sparse SwiftUI plan passed 18/18, batch and probes each lost 1/18. Compact passed 54/72 immediate checks across both toolkits and had 18 partial large snapshots. No stale return was treated as a verified task.

Resource p50/p95 for settled SwiftUI 96 dense warm attempts. Startup spans eight settled sessions per arm. CPU is process user plus system time in ms, excluding Python and monitor. Fixture CPU includes audit. Physical footprint is post-read MB summed across participating driver processes. CUA includes server and MCP bridge. CSV also records RSS and summed peak bytes. Reply sizes use the fixture status and counters line including newline, worker bytes with headers or MCP line without newline. The plan returns no tree. Transport, serialization and scope differ.

| Arm | Driver CPU | Fixture CPU | Footprint MB | Reply bytes | Startup ms |
|---|---:|---:|---:|---:|---:|
| Plan | 1.45/1.79 | 15.99/17.90 | 3.69/3.80 | 12/12 | 33.26/44.53 |
| Batch | 2.12/2.54 | 22.66/24.84 | 4.19/4.39 | 7325/7328 | 34.97/37.91 |
| Probes | 4.65/5.20 | 56.61/59.09 | 3.85/4.00 | 144/144 | 36.41/38.45 |
| Compact | 3.87/4.26 | 28.91/30.60 | 57.31/57.35 | 10178/10183 | 47.83/52.23 |

## Reproduction

From the driver root, replay the offline summary with Python 3.13+.

```sh
python3 -B local/ax-window-state/report.py
```

For isolated never-key fixtures on Apple silicon with existing AX access, Swift 6 and clang with C++20, use a private scratch directory. The test command covers the silent duplicate with equal and unequal values, recovery without an event, layout invalidation, silent structural overflow, protected fields, modal and sheet refusal, sticky replacement and cancellation. The full command also downloads the pinned comparison binary and writes fresh CSV files under scratch. Remove the scratch directory after reviewing results.

```sh
export MAKO_THREAD_SCRATCH_DIR="$(mktemp -d)"
sh local/ax-window-state/run.sh --test
sh local/ax-window-state/run.sh
```
