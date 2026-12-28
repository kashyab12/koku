# Explicit foreground binding in the Pluma fixture

Staged against public mako-driver a07791c85eea6bd9bfba4cf61b61adde1e1b4f01 on 2026-12-28 UTC. Apply only in a disposable test tree. The four-file changes.patch removes both generated headers. The two C++20 builds share fixture.hpp directly and use only its channel and spawn helpers. The existing fake launcher is untouched.

The public methods are bind(pid, title) and bindForeground(pid, title). A private scoped enum chooses zero or the existing MD_ALLOW_FOREGROUND for one OPEN. There is no raw flag parameter or persistent preference. Both methods share request validation, deadlines and receipt handling. The default stays zero. No adapter, worker, ABI, permission or wire changes. No exact command 8.

## Reproduce

Extract this directory under local/ at the pinned revision. From the root of a disposable staging tree with Docker Linux ARM64, cached Debian digest from run.sh, tar, patch and awk, use the following commands. Dependency setup alone requires Debian mirrors. The wrapper disconnects the container and checks loopback before sending source. It uses no host mounts. Use only generated fixture input. Do not repeat an uncertain action or reuse a desktop. Each new experiment should predeclare fresh orders and matching expected keys.

    p=local/native-pluma-opt-in
    patch -p1 < "$p/changes.patch"
    sh "$p/run.sh" "$(mktemp -d)/trial"

The old run.sh still selects 10, 36, 65, 92 by default after patching. For the historical generated-header implementation use the unpatched pinned revision. Review existing evidence offline without running any desktop commands.

    awk -f local/native-client-pluma/verify.awk local/native-client-pluma/evidence/log4
    sh local/native-pluma-opt-in/check-log.sh local/native-pluma-opt-in/evidence/session.log

## Checks

The synthetic transport refuses OPEN. parity.cpp pins complete v1 bytes, method signatures, zero flags after an opt-in refusal and invalid-title handling. The real adapter runs in fresh unprivileged Xvfb, Openbox and D-Bus sessions. Each order gets its own home. The negative cases expect x refused by default, z stale and q unmet on the foreground path. Each must have zero verified steps. The three edit sequences were fixed before execution. They insert es then lb for 27, wn then hb for 54 and es then hb for 81, saving after each pair.

The original C++ audit reads AT-SPI independently of the worker. It checks focus, active frame, title, target and sibling contents and both files around each RUN, then starts another Pluma PID to verify both files. The log verifier checks first lines, receipts, audit totals and PID changes. Screenshots come from the reopened guest displays. No Python client, oracle or task script. Packages may include Python transitively. No live model, speed comparison, production or other platform test. This small sample cannot establish reliability or durability beyond reopen.

## Outcome on Linux ARM64

One invocation completed all four desktops with Pluma 1.26.0-1+deb12u1. Order 14 stayed unchanged. Orders 27, 54 and 81 reopened with eslb, wnhb and eshb respectively before the original first line. Across 25 RUNs there were 12 verified edits, six verified saves, one default refusal, three stale generations and three unmet conditions. There were 58 successful audits, four distinct reopen PID changes, no unknown deliveries and no action retries. All eight intentionally damaged logs failed verification. Historical log4 passed its original verifier. The older orders were not executed again. Tar warned about ignored macOS provenance metadata. Screenshots can still show the loading message after the buffer checks.
