# C++20 and Zig full worker comparison

**Recommendation for the next integration experiment: C++20.** The native
measurements do not establish a latency winner. C++ already builds the
Windows adapter, the candidate uses the operation and status constants from
the shared header, and the Mac and Linux builds can use the existing Clang
toolchain. The Zig implementation keeps its own constants. Either option
still needs checks against changes to the C bridge signatures. This is a
maintenance judgment, not a demonstrated advantage in language safety.

Keep Blood as the reference while the contract is experimental. The
[C++](cpp/) and [Zig](zig/) candidates replace the complete
worker policy. They share the same C bridge and OS libraries. They do not
rewrite the accessibility or capture code. These trials compare workers,
not CUA or the startup of Mako Control. All tests are manual.

## Evidence

* [Protocol tests](parity/) found identical reply streams on the fake adapter
  across Blood, C++20 and two Zig modes. Shared defects can pass this check.
* [Linux ARM64](linux/results.md) used the same GTK adapter on X11 and Weston.
  Each candidate verified 48/48 valid presses. C++ verified 44/48 edits and
  Zig 43/48. The nine stale refusals had no observed effect. Both stripped
  executables occupied 67,816 bytes.
* [Windows x64](windows/) used private Win32 fixtures. Each candidate passed
  28 launches, 168 warm reads, 84 edits, 84 presses and 56 negative checks
  across the two completed batches. An [earlier C++ press](windows/raw/batch1.jsonl)
  ended with unknown delivery and was never replayed. There was no paired
  Zig result for it. Reliability remains unresolved.

All reported native latency intervals include equal performance. Ratios in
the underlying Linux and Windows reports use opposite directions. Compare
the times within each row. OS, fixtures and verification costs differ.
Zig used ReleaseFast in both native studies. The Mac protocol tests also
covered ReleaseSafe. Neither native study measured live foreground input,
model inference or GPU workloads.

## Before switching defaults

Keep a single versioned wire contract and derive or check worker declarations
against the C interface. Preserve the no-replay rule for uncertain delivery.
Repeat on large, changing trees and record the exact target state on failure.
Measure the first verified result through Mako Control before choosing a
deployment model. No performance result here requires replacing Blood.
