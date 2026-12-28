# Can Mako supply the desktop and keep execution?

Public documentation review, 2026-12-28. This updates the public interface question in the [earlier review](README.md). Only OpenAI public documentation was used as evidence.

**Direct Skydive integration remains unverified.** [Meet Skydive](https://openai.com/index/meet-skydive/) describes a ChatGPT desktop experience with continuous video, concurrent inference and local input. I found no public interface there or in the developer guides below to inject an external desktop feed, receive Skydive proposals and substitute Mako as executor. Shared usage limits do not establish that capability. This is a limit of the documentation reviewed. Any private arrangements are unknown. Keep this route disabled pending an explicit supported contract.

**A separate supported interface exists.** The [Responses computer tool](https://developers.openai.com/api/docs/guides/tools-computer-use#use-the-computer-tool) lets an application handle structured actions on a compatible model. An initial call can request a screenshot alone. The application returns a screenshot in a `computer_call_output` with the corresponding `call_id`. This gives Mako a place to enforce its own scope and review before any capture or action. A completed call means generation finished. It proves no effect. This turn-based exchange establishes neither continuous Skydive inference nor comparable latency.

[Sign in with ChatGPT](https://developers.openai.com/siwc/quickstart) describes separate user authorization for eligible open-source clients. [Models and inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference) requires account-specific availability, `store:false`, `stream:true` and terminal `response.completed` for that HTTP flow. Early output can precede failure. Those pages do not establish computer-tool access, image access or screenshot continuation under that grant. Verify all three and the required history handling before enabling it. Never infer authorization from an existing Codex session or silently switch billing.

## Offline scope

The [C++20 sketch](../../components/inference/proposal.hpp) models one outstanding observation and one proposed action. No frame bytes, OS handles, credentials or provider IDs cross this local boundary. The adapter is optional and has no execution path. Run the [synthetic cases](../../local/tests/inference-proposal.cpp) from the repository root with a private temporary output path.

```sh
c++ -std=c++20 -Wall -Wextra -Werror -pedantic local/tests/inference-proposal.cpp -o "$MAKO_THREAD_SCRATCH_DIR/probe"
"$MAKO_THREAD_SCRATCH_DIR/probe"
```

A future adapter must retain the original observation locally, map provider call IDs to fresh requests, inspect the entire terminal response and count all calls and actions before filtering. Reject malformed or mixed output and lossy conversions, including modifiers, scaling and overflowing integers. Never take binding metadata from model text. Only an explicit absence of outstanding checks can yield clear review. No action in a batch may be extracted on its own.

Assessment compares that original binding with independently refreshed local state. Coordinates are zero-based in the exact unscaled image. A changed window, layout, focus, takeover or cancellation must invalidate the binding. The caller must retire request IDs atomically to prevent reuse. This pure function has no replay memory, clock, capture, transport, approval or dispatch. A proposal still needs separate authorization, fresh target checks and effect verification. Never replay uncertain outcomes. No account, model, desktop or performance was tested.
