# Native Pluma fixture

Base mako-driver 4a5cfb24884ecad11d276f8c4eb6f4ab7570cbd0, Linux ARM64 Docker, 2026-12-28 UTC. Extract at the driver root. Only run via the wrapper in a trusted checkout. Requires the cached Debian digest in run.sh, Docker, tar and awk. Package installation uses Debian mirrors before disconnection. No source, application session or input reaches the guest before disconnection. No host mount. Run from the driver root.

    awk -f local/native-client-pluma/verify.awk local/native-client-pluma/evidence/log4
    sh local/native-client-pluma/run.sh "$(mktemp -d)/trial"

The wrapper packages the commands used here. I ran prepare.sh once and send.sh separately for each revision in that disposable container. I syntax checked the combined wrapper. Each order gets a new unprivileged home, D-Bus, Xvfb, Openbox and generated files. The shell compiles two C++20 binaries with GCC and warnings as errors. Python may be installed transitively. The driver, task and independent audit use no Python. No model, host input, exact command 8, delta environment option or changed worker, protocol, ABI or deadlines. Worker v1 has the original 1 s client TREE budget. RUN uses the workflow's 5 s budget.

## Scope and gap

The stock fake launcher strips the desktop environment and loads only md_fake.so. We leave it alone, reusing only its socket and spawn helpers with a private worker launched inside the isolated desktop. Stock Client::bind sends flags zero. Order 10 exercises the unchanged client and demonstrates MD_REFUSED with verified count zero and unchanged buffers and files. The edit arm uses a disposable generated header with one explicit bindGuest method in place of bind passing MD_ALLOW_FOREGROUND. See the full diff in evidence/log4. This is evidence for an opt-in client extension. The stock API cannot perform these foreground edits. No repository defaults change.

The script mirrors the two tasks in local/agent-task-metrics and the Pluma observation schedule in local/editor-task-cost/client_gate.py. It derives six scripted keys from each order and checks the tree against the known buffer. No inference or timing comparison. Each action has a focused textbox precondition and a title or text postcondition. Before and after each RUN, a separate AT-SPI client verifies the live unique active frame, title, focused editor and sibling text using references obtained at launch, and checks both files byte for byte. Fresh Pluma PIDs reopen both files. Screenshots are from those guest displays immediately after the buffer checks, sometimes while the status bar still says loading. The AWK check independently pins the key sequences, receipts, audit counts, first lines and PID changes. It accepted log4 and rejected log3.

## Attempts

- log1 used an 80 ms quiet check. Order 24 succeeded. Baseline 10 and the first priority edit of 57 and 83 stopped on stale receipts.
- log2 failed to compile after a quoting error in a development edit. No actions.
- log3 used the metrics burst schedule and full tree rescans during audits. Baseline and 57 passed. Final saves for 24 and 83 were stale. There is no evidence of a single cause.
- log4 uses the same burst schedule and retained AT-SPI references. All four passed. Orders 36, 65 and 92 each rejected a stale generation and a mismatched buffer, verified four edits and two saves, and reopened with prefixes wnlb, esha and wnha. The sibling stayed unchanged. All three edit attempts and the stock refusal had distinct fresh reopen PIDs. No unknown receipts, no action retries. Only read-only observations can repeat. Any unexpected receipt stops that desktop.

Across development, 5 of 9 edit desktops completed. Do not extrapolate reliability or speed from these small changing samples. No durability beyond fresh reopen, production, live model or other platform checks.
