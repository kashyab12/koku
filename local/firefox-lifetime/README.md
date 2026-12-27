# Firefox modal lifetime

2026-12-27, driver 865e8f5b43979c2c61b79ec97f4ad85b5789e894.
Opt-in P9b diagnostics only. The disposable patch applies after
local/firefox-continuity/run.py stages experiment.diff. No guard, input,
worker policy, protocol, ABI or default changes. General exact command 8 stays off.

## Reproduction

Use the prerequisites of ../desktop-matrix. From the driver root run
the first two commands in a disconnected Bookworm ARM64 build container
with the matrix packages and patch. Run the rest on the build host with
Python 3.10+, Git, curl and Linux ARM64 Docker. The setup fetches the
original pinned CUA binary and smoke helper, skips the unused VS Code
archive and disconnects before staging the guest. No host mounts or NIC
in the 5 GiB QEMU guest. Each row gets its own home, profile, session bus,
Xvfb display and unprivileged Firefox process.

    l=local/firefox-lifetime
    python3 -B "$l/test.py"
    python3 -B local/desktop-matrix/test_tasks.py

    l=local/firefox-lifetime
    python3 -B "$l/test_classify.py"
    out=$(mktemp -d)
    python3 -B "$l/run.py" >"$out/results.jsonl" 2>"$out/trace.txt"
    python3 -B "$l/classify.py" "$out/trace.txt"
    python3 -B local/firefox-continuity/report.py <"$out/results.jsonl"

The last command exits 1 for a failed trial. The recorded run separated
container setup from staging to reuse that disconnected builder for tests.
trace.txt starts at the guest build. The wrapper is for reproduction.
The diagnostic callback records GVariant tuple type, signal path, sender,
bound owner, payload owner and membership as seen before P9b handles
each removal. The AT-SPI subscription already filters by sender. P9b
compares paths only within that stream, so a foreign payload owner could
also revoke. The classifier keeps that case separate. The order is callback
order, not a timestamp for the browser's internal changes. OBS enter is
printed after a successful send, before the dispatch status line.
After timing and screenshot capture, a fresh D-Bus connection queries
GetRoleName on the saved page field, document and window while Firefox
is still running. No readback contributes to verification or sends input.

## Decision and evidence

Stop on genuine AT-SPI identity loss. Keep P9b disabled. No fix or
retry. Firefox ESR 153.9.0, CUA 0.86.1-nightly.20261225.51723782266.
Both pinned hashes passed. See trace.txt lines 58–78 for seed 4172.
After Enter succeeded at generation 120, six document child/text
notifications and five other property notifications preceded the sole
Cache.RemoveAccessible. Its GVariant parameters were ((so)), a single
(so) structure on the wire. Bound owner, signal sender and payload owner
were all :1.0 on that disposable bus. The signal source was the cache.
The referenced accessible ended in /85, both the outgoing textbox and
the saved return field. The verified and validating sets were empty.
P9b lost the binding before subsequent state and caret events and
returned stale at 133. The worker reported unknown. No y or Escape
followed. A fresh role query got UnknownObject for /85, document web
for /65 and frame for /2. This rules out a malformed or unrelated
notification in this transition. The screenshot still showed the edit,
intact decoy and initial memo. The fixture calls showModal() and keeps
the DOM input, but visual and DOM continuity cannot prove AT-SPI
continuity. The lifetime after closing was not tested on that binding.

| Arm | Seed | Audits completed | Workflow seconds | Outcome |
|---|---|---|---:|---|
| CUA | 4172 | End x Enter y Escape | 18.606 | Pass |
| P9b | 4172 | End x | 14.590 | Unknown after Enter |
| P9b | 8236 | End x | 13.933 | Stale before Enter send |
| CUA | 8236 | End | 8.186 | press_key failed on x |

The second worker saw child and property changes between probes and
dispatch rejection at 123. No removal was observed there. CUA's failure
cause beyond press_key is unknown. All failures retained. The original
five-step checks stayed in place and stopped on failure. The report
exited 1 as expected. Fresh results are 0/2 vs 1/2, separate from the
prior 0/10 vs 10/10. No speed inference or extrapolation to earlier trials.
Each guest proof was SHA-256 matched and reread with tasks.inspect.
The successful CUA image shows ymemo after y by design, with the final
closed state recorded by the Escape audit. The three failed images match
after_failure. The images remain separate evidence outside this archive.

Scripted tests exercise malformed, unrelated, duplicate and matching
removals, foreign owner with matching path, sticky loss through simulated
remount, missed hints, silent same-label replacement, duplicate focus,
modal return, cancellation and refusal to resend. These use fake reads
and sends. No live remount, real modal return on the revoked binding,
general exact-window runtime suite or production validation was attempted.
