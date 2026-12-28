# Sharing desktops through one dispatcher

Include session_pool.hpp for an optional C++20 layer over [Session](session.md).
Use one long-lived native_cu::SessionPool<Transport, N> for all agents that
might touch the same desktop. It adds a fixed array and one mutex. Admission
scans at most N slots. Calls do their transport work outside the lock.
There are no background threads, queues, implicit retries or wire changes.

## Host contract

The pool is a trusted host object. Never expose it or its administrative
methods directly to agents. Authenticate every call and supply nonzero
host-assigned IDs. Keep a per-agent handle table and route receipts only
to their original owner. Revoke on disconnect or loss of authority.

* Agent identifies one authorization lifetime. Stream identifies one fresh,
  private worker connection, including all aliases. Pass a unique_ptr and
  never share the underlying descriptors or wrap them again. Admission
  checks stream IDs, it cannot detect duplicated OS resources. A rejected
  admission leaves the named unique_ptr with its caller.
* Desktop identifies the entire shared input and focus domain. Use the same
  stable ID across apps, windows, users and remote routes that can interfere.
  If unsure, share one ID. Separate pools and processes need an external
  coordinator. A lane provides no OS isolation or protection from humans,
  other processes or background changes. Independently enforce sandboxing,
  target permissions and fresh authorization of every action.
* Bound worker creation before admission, retained plans and handles,
  request sizes before copying steps, caller threads and per-agent quotas.
  N includes detached slots awaiting cleanup. Use deadline-aware transports.
  Keep the pool alive until calls finish and every worker has been reaped.

## Background-only actions

For background requests, use a separate host routing decision before opening
a lane. Pass only host evidence about the actual worker and target.

```cpp
using Pool = native_cu::SessionPool<native_cu::Pipes, 8>;
// Only after verifying a dedicated guest and the private worker connection.
auto h = pool.admit_background({agent, desktop, stream}, std::move(io),
                               Pool::Isolation::host_isolated);
```

Shared or unknown isolation throws std::invalid_argument before any bind
and leaves io with the host. Stop there. Never fall back to ordinary admit,
activate a window or try to restore focus. The host must maintain isolation
through cleanup, including input, display, clipboard, notifications and
application services. Disable guest integration that can affect the user.
Never accept the isolation claim from an agent. A private profile, hidden
window, zero foreground flags or a separate lane cannot establish it.

Use the same bind, probe, plan and begin calls. Only button PRESS without
a payload and textbox SET with a value are eligible. Both require a name
field and zero coordinates. One unsupported step
rejects the entire plan before RUN. The immutable plan belongs to that
session. Keep checking authorization for every target, predicate, value
and effect. Isolation grants no permission. Revoke if authority changes.
Already admitted work may finish, so keep the boundary in place. The usual
cancellation, unknown outcome and retirement rules below apply.

No bundled adapter proves shared desktop actions cannot interrupt the user.

* On macOS, AXPress and AX value changes can trigger UI or focus changes
  in the target. PID-directed events require foreground permission.
* On Windows, UI Automation providers can activate a window, even when
  SendInput is disabled. Disabling automatic UIA focus gives no guarantee
  about the provider.
* On Linux, AT-SPI actions can open dialogs or move focus. X11 key and
  pointer operations and focused insertion require foreground permission.

Browser WebDriver and Calc UNO are separate components outside SessionPool.
Verify their isolation and authorization independently. A private browser
session alone gives no desktop isolation. The Calc workflow also checks
foreground state. Neither component grants a background lane.

## Dispatch

For example, with a fresh std::unique_ptr<Pipes> named io and host IDs,
start with the following.

```cpp
native_cu::SessionPool<native_cu::Pipes, 8> pool;
auto h = pool.admit({agent, desktop, stream}, std::move(io));
auto binding = pool.bind(agent, h, pid, title);
```

Use ordinary binds only. After MD_OK, call pool.plan(agent, h, steps),
pool.begin(agent, h, plan, ms), then pool.receive(agent, h). Inspect status,
verified and cause per Session. Use pool.probe(agent, h, condition) for
fresh evidence. A dispatched run invalidates peer observations on its
desktop. After a known outcome, a previously bound peer needs a successful
probe and a new plan even when generations match. Recheck authority first.

One call at a time per lane. Bind, probe, plan and every run conservatively
share the desktop reservation. Busy rejects contention before I/O. A stale
plan, dirty lane or wrong owner raises a logic error. There is no fairness
queue. The host schedules independent desktops concurrently. Between begin
and receive, pool.cancel(agent, h) may be issued once. Cancellation still
requires draining and ends action eligibility even if completion wins.
An already blocked receive cannot be interrupted by another pool call.

## Retirement

1. When possible, explicitly close a drained session with pool.close(agent, h)
   and check its result. Never close after MD_UNKNOWN or a lost exchange.
   Unknown outcomes revoke the lane and fence the desktop immediately.
   Never replay uncertain actions or an unverified suffix.
2. The host can call pool.revoke(h) at any time. Calls already admitted
   may still dispatch and finish. Account for their receipts even after
   revocation. pool.detach(h) also revokes and returns Busy while a call
   is active. Wait for that call's completion before detaching. No new
   exchanges can enter. A detached undrained run is uncertain.
3. Take the returned transport, dispose of it, close borrowed descriptors,
   terminate and reap the worker under a host deadline. If uncertain,
   reconcile externally. Only after both duties succeed, attest with
   pool.release_after_cleanup(h). Otherwise keep the slot reserved and
   persist the fence across host restart. Destruction sends no messages.
   A new admission always creates a new session and needs a fresh bind.

## Local verification

From the driver root with Clang on macOS or Linux, standard descriptors
open, normal SIGCHLD and a private absolute TMPDIR, run the following.

```sh
sh local/tests/session-pool/check.sh release
sh local/tests/session-pool/check.sh sanitize
sh local/tests/session-pool/check.sh thread
```

The last mode instruments the pool test process with ThreadSanitizer.
The fixtures use disposable v1 workers and scripted transports only.
