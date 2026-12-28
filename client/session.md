# Verified batches on one binding

Include session.hpp alongside the [stock client](README.md). Use a fresh
exclusive transport per worker and one serialized owner per session.
Use the optional [session pool](session_pool.md) to coordinate multiple
agents sharing a desktop while independent desktops progress concurrently.

1. Construct `native_cu::Session session(io)` and check
   `session.bind(pid, title).status == MD_OK`. Only ordinary binds are exposed.
   A successful bind or `session.probe(condition)` returns the current generation.
2. Supply 1–32 explicitly authorized Step values for this binding with
   generations and before and after conditions. Call
   `auto plan = session.plan(steps)` and `auto result = session.run(plan)`.
   The plan copies the steps and binds them to this session's last receipt.
   Even a successful probe at the same generation supersedes older plans.
   The first generation must match locally. The worker checks each generation
   and verifies each postcondition. The wrapper never fills in generations,
   authorizes input from observations, splits a plan or retries a suffix.
3. Inspect status, cause and verified on every RUN reply. Only the first
   verified steps are confirmed. A successful run allows a new explicit plan.
   Any unsuccessful probe or run ends action eligibility. For cancellation
   use `session.begin(plan, ms)`, optionally `session.cancel()` once, then
   `session.receive()`. Cancellation ends eligibility even if completion wins.
   These calls are synchronous.
4. After draining, call `session.close()` once if `session.can_close()` and
   inspect its status. MD_UNKNOWN or a thrown native_cu::Unknown ends all
   exchanges immediately. Discard the stream, reconcile externally and never
   replay uncertain work. Destruction sends nothing. Always close the pipes
   and reap the worker. A new session needs fresh observations and authority.

From the driver root with a private absolute TMPDIR and standard descriptors
open, run the following on macOS or Linux with Clang.

```sh
sh local/tests/session/check.sh release
sh local/tests/session/check.sh sanitize
```

The tests use disposable v1 fake workers and scripted cancellation races.
They require normal SIGCHLD handling and use no desktop or live model.
