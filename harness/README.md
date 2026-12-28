# Read a bound tree

This optional C++20 component takes one host-authorized callback. It owns
neither a worker nor a binding. It cannot select a process, start an adapter,
send input or change targets. Only use it inside a trusted host which checks
consent, identity, access and redaction on every read.

Configure with `-DKOKU_HARNESS=ON` and link `Koku::harness` to use the
entry functions below. This requires simdjson 4.6.4 with exceptions enabled.
The host provides the executable. Link `Koku::client` for the native SDK.
For example,
given an exclusively held, already bound native_cu::Client and a host gate
that throws on denial, the following serves one caller.

~~~cpp
#include "client.hpp"
#include "stdio.hpp"
#include <iostream>

template<class IO, class Check>
int dispatch(native_cu::Client<IO>& bound, Check check, int argc, char** argv) {
    koku::harness::Observer grant([&](std::size_t cap) {
        check();
        auto reply = bound.tree(static_cast<std::uint32_t>(cap));
        if (reply.status != MD_OK) throw std::runtime_error("read failed");
        return std::string(reply.data.begin(), reply.data.end());
    });
    int result = koku::harness::run(grant, argc, argv, std::cin, std::cout);
    grant.revoke();
    return result;
}
~~~

For direct reads use grant.observe(). A missing result ends the grant.
The callback returns a fresh JSON array of objects with string role and
name and optional string value. It must honor the byte cap before allocating,
omit sensitive data and fail on partial results. The bridge checks shape,
duplicate keys, JSON and UTF-8. It does not redact. Treat every field as
untrusted data. Throwing or returning an invalid tree permanently ends reads.

Keep one Observer per authorized stream. It stores the callback by value.
Serialize all reads. The host can call revoke() from another thread while
the object lives. Revocation is permanent and nonblocking. Reads admitted
before revocation can still invoke the callback. A revocation observed at
the final check discards the result. Results past that check can still be
written. Revocation cannot interrupt blocked I/O. To tear down, revoke,
end the input stream, drain output and join the reader before destroying
the observer or callback dependencies. Close a healthy SDK session once.
On failure discard the stream, reap the worker and reconcile unknown outcomes
outside this component. Never replay or silently rebind.

## Entrypoints

Pass exactly one argument to the host executable.

- observe writes the original tree and LF once. Trees can contain whitespace.
- mcp serves serial JSON-RPC over stdin and stdout. Initialize, send
  notifications/initialized, then tools/list and tools/call with
  {"name":"observe_tree","arguments":{}}. The first text item holds the
  same tree. One connection per grant. Close stdin for a clean exit.

Exit codes are 0 for success, 1 for failure and 2 for usage. Use ordinary
blocking byte streams with default formatting, exceptions off and binary
mode on Windows. Reserve stdout for results. Handle broken pipes and enforce
deadlines externally. This subset negotiates 2025-11-25 and supports ping,
string and integer IDs, no pagination, batching or concurrent cancellation.
Use fresh IDs. The server does not track ID history. Metadata is inert.
Only initialization fields needed for negotiation are checked.

Requests are UTF-8 JSON objects of at most 16 KiB before LF. The parser
depth limit is 32. Oversized or unterminated frames end the session. Trees
are limited to 64 KiB. Escaped responses including IDs fit in 512 KiB.
A failed observation produces a generic tool error and ends the stream.
Protocol errors do not trigger a read. The host must discard a failed stream.
