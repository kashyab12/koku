# Experimental workflows for known revisions

Use this only when the target guarantees the possible revisions in advance.
For dynamic tasks, [let the host decide after each observation](README.md#choose-how-to-run-actions).

Include workflow.hpp for one synchronous C++20 invocation on a bound
[pool lane](session_pool.md). Use SessionPool<workflow::Bounded<IO>, N>
for the entire desktop domain. The wrapper passes the tighter of the
client and workflow deadlines to the original transport, such as Pipes.

Keep a trusted registry of reviewed workflows keyed by authenticated
owner, binding and permitted operation. Expose only the operation ID and
validated parameters. Independently authorize all possible steps, fields,
values, observations and effects for this invocation. Never compile model
text, load a supplied library or accept caller-defined plans or handles.
Serialize the whole invocation on its lane. Keep the spans immutable and
alive through return. The pool still checks owner and desktop on each call.

## Save a draft on a controlled form

The host authorizes either filling a blank subject and saving, or saving
an already matching subject. The form fixture has documented revision
numbers for these two states. Supply explicit approved generations from
the host. Never infer revisions by adding one to an arbitrary app's
generation. Even at the expected generation the worker must verify the
actual field, check the postcondition is absent, dispatch and verify it.

```cpp
#include "workflow.hpp"

template<class IO, size_t N>
auto save_draft(native_cu::SessionPool<native_cu::workflow::Bounded<IO>, N>& pool,
                uint64_t agent, const auto& lane, uint64_t blank, uint64_t filled,
                const std::atomic_bool& stop) {
    using namespace native_cu;
    using namespace native_cu::workflow;
    Condition empty{"textbox", "Subject", ""};
    Condition ready{"textbox", "Subject", "Weekly review"};
    std::array steps{
        Step{blank, MD_SET, empty, ready, ready},
        Step{filled, MD_PRESS, ready, {"label", "Draft status", "Saved"},
             {"button", "Save draft"}}
    };
    std::array routes{Batch(steps), Batch(steps).last(1)};
    std::array stages{Stage{{"label", "Editor", "Draft"}, routes}};
    return run(pool, agent, lane, stages, {2, 1500}, stop);
}
```

A stage probes once and selects the single batch beginning at the returned
generation. Any failed probe (including MD_UNMET), unmatched generation or
failed run stops the workflow. No retry, suffix replay or rebasing. Use
another stage where the next choice depends on a new verified observation.
A generation alone proves no state. v1 cannot read arbitrary field values
this way. Use another host decision when the permitted routes are unknown.

## Bounds and retirement

Preflight accepts 1–8 stages with 1–4 nonempty alternatives each, unique
starting generations, at most 32 actions across the longest path, named
button presses and textbox sets only, and fields up to 2048 bytes each.
The host may lower the action limit. Supply 1–60000 ms for all stages.
Use synchronous deadline-aware I/O on the calling thread. The absolute
steady-clock cutoff includes preflight, probes, runs and draining. Worker
timeouts are relative. OS scheduling, host lock stalls and uninterruptible
adapter calls can outlast the cutoff. Supervise worker lifetime separately.

Set the sticky stop flag to prevent later dispatch. A stop observed just
after begin sends one cancel and drains. A blocked receive cannot be
interrupted by the pool. A late stop can leave a whole batch verified.
Read status, cause, verified action count, completed batch count and last
received generation, even on cancellation. MD_UNKNOWN (including a lost
reply at the cutoff) takes priority. Retire and reconcile as described in
the pool guide. Never reuse a failed invocation or retry uncertain work.

On macOS or Linux with Clang and a private absolute TMPDIR run
`sh local/tests/workflow/check.sh release` or use `sanitize`. Tests use
only scripts and disposable fake workers. CSV modes 0, 1 and 2 measure
single-step calls, existing batches and one workflow respectively.
