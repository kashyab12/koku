# Mako Driver

An experimental native desktop driver for [Mako](https://github.com/Verbiflow/mako). The goal is to let an agent work in a chosen window on macOS, Windows and Linux, including applications that draw their own controls.

**Status** — The [C interface](include/md_driver.h) is a draft. Platform support and performance are under development. There is no production release yet.

## How a session works

1. Bind to a process and an exact window title. Refuse ambiguous matches.
2. Read accessible controls or capture the window's pixels. Keep the observation generation used to choose the target.
3. Send one action with that generation. Stop if the target has changed.
4. Check the expected effect. A successful dispatch alone cannot establish that the application saved an edit.

A caller must handle uncertain delivery without replaying the action. For example, if the driver loses its connection after a click, first check whether the operation took effect.

## Measuring performance

We measure time to a verified outcome. A useful comparison keeps permissions, output resolution, target selection and verification equivalent. We report failures and focus changes alongside latency so a missed action cannot count as a speedup.

## Check the interface

Run these checks from the repository root with a C and C++ compiler installed.

```sh
cc -std=c11 -x c -fsyntax-only include/md_driver.h
c++ -std=c++17 -x c++ -fsyntax-only include/md_driver.h
```
