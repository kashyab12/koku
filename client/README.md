# Embedding the v1 worker client

This opt-in C++20 library is header-only. Keep client/ beside include/md_driver.h.
No generated headers, adapter linkage, fixture or Python runtime is required.
Include client.hpp for the codec or pipes.hpp for the macOS and Linux transport.
For Windows, use [WindowsPipes](windows_pipes.md) with private overlapped
byte pipes. The following example is for macOS and Linux.

```sh
c++ -std=c++20 -pthread -Iclient -c example.cpp
```

The caller supplies two exclusive private pipes connected to a fresh trusted
worker's stdout and stdin. Pass only the parent ends. Keep diagnostics separate.
The caller chooses the worker and adapter, closes unused ends, and owns process
lifetime, descriptor cleanup and reaping. Construction enables O_NONBLOCK and
on macOS suppresses SIGPIPE on the request descriptor. These changes persist
even after destruction. Discard both ends on setup failure.

```cpp
#include "pipes.hpp"

native_cu::Reply observe(int from_worker, int to_worker, uint32_t pid,
                         const std::string& title) {
    native_cu::Pipes pipes(from_worker, to_worker);
    native_cu::Client client(pipes);
    auto opened = client.bind(pid, title);
    if (opened.status != MD_OK) return opened;
    auto tree = client.tree(65536);
    if (client.stopped()) return tree;
    auto closed = client.close();
    if (closed.status != MD_OK) return closed;
    return tree;
}
```

Use one serialized owner and one client per stream. Each bind sends zero flags.
Only call bindForeground(pid, title) with permission for that bind. It sends
MD_ALLOW_FOREGROUND once. The next ordinary bind still sends zero. Commands
are OPEN through CLOSE (1–7). The worker checks UTF-8 and operation grammar.

- Read status before using data. Failed size hints do not carry payloads.
  Tree bytes are opaque JSON and frames are tightly packed BGRA. Caps are
  4 MiB and 64 MiB respectively.
- For run(steps), provide up to 32 steps with observed generations and before
  and after conditions. Inspect verified even on failure. MD_STALE can follow
  a verified prefix. Observe again before planning more work.
- For cancellation use begin_wait(since, ms) or begin_run(steps, ms), optionally
  cancel() once, then receive() the original result. Cancellation can race
  completion and is sticky until close. Calls are synchronous. There is no
  concurrent interrupt of a blocked call. Writes, cancellation and receipt
  share a monotonic deadline of the worker budget plus two seconds.
- A returned MD_UNKNOWN preserves cause and verified. A transport error,
  short response or invalid receipt throws native_cu::Unknown. Both stop the
  client. Discard the stream, reconcile externally and never replay an uncertain
  action. Destruction sends nothing. Local invalid arguments and overlapping
  requests throw before dispatch.

## Fake-only checks

From the driver root run `sh local/tests/native-client/check.sh release`
or replace release with sanitize for ASan and UBSan. Use a standalone shell
with standard descriptors open, normal SIGCHLD handling, Clang, shasum and a
private absolute TMPDIR. The test builds a disposable worker with only the v1
fake adapter. It compares five exchanges with historical request and reply
hashes and checks foreground bytes separately. No desktop access is needed.

## Choose how to run actions

Keep decisions in the host when the next action depends on a result.
For example, search first, inspect the returned rows, then choose a unique
match. Use a fresh observation and the actual revision for the next step.
Never predict how many revisions an action will cause. The raw client
provides tree, frame and wait operations. The session pool exposes exact
probes and cannot fetch those observations. Keep one owner per transport.

Use a [verified batch](session.md) when every required revision and
condition is known. The experimental [workflow helper](workflow.md)
selects among fixed, preapproved revision tables. It adds a probe per
stage and cannot discover new values or generate a plan from them.
