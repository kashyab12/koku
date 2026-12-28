# Offline Responses adapter

This optional C++20 header requires simdjson with exceptions (tested with 4.6.4).
Enable MAKO_CU_RESPONSES and link Mako::responses. Transport stays external. From the repository root run

```sh
c++ -std=c++20 -Wall -Wextra -Werror -pedantic local/tests/inference-responses.cpp $(pkg-config --cflags --libs simdjson) -o "$MAKO_THREAD_SCRATCH_DIR/responses"
"$MAKO_THREAD_SCRATCH_DIR/responses"
```

The [computer guide](https://developers.openai.com/api/docs/guides/tools-computer-use)
describes ordered actions and screenshot replies. The [SDK call type](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response_computer_tool_call.py)
defines safety checks and identifiers. This subset follows the local contract in proposal.hpp.
It establishes no Skydive or account access.

1. Use one serialized Exchange per bounded generated scenario. Begin with a trusted Observation
   using increasing request IDs. Supply that local tag to finish with a terminal response object
   or response.completed event. A matching delivery consumes the request even on failure.
2. Require a completed response with explicit null error and incomplete_details, exactly one
   completed computer call and one action. Even accompanying reasoning is rejected. Only
   screenshot and unmodified left click are representable. Missing or malformed safety lists
   stay unknown, nonempty lists stay pending. Neither yields a proposal or feedback.
   JSON is limited to 1 MiB and depth 32. IDs use 1–256 visible ASCII characters.
3. Run assess on independently refreshed state. The caller enforces single consumption,
   user authorization, target and effect checks. Cancel on interruption or mismatch.
   Never retry uncertain actions. ID memory lasts only for this exchange and cannot invalidate
   copies of returned data.
4. After verification supply a separately approved GeneratedFrame for the same request,
   target, generation and dimensions with a newer frame number. A matching attempt consumes
   the pending call. Feedback produces one computer_call_output item. The caller attests
   to origin, PNG content and dimensions. The adapter checks standard base64 syntax and
   padding up to 16 MiB encoded. Tests use dummy bytes. No images are decoded or captured.
   Conversation history and any future transport remain external.
