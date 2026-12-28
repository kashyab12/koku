# Linux ARM64 fake-worker checks

Tested against mako-driver 8a861e1ccf57682b83f02f52e8a7f53467418134. No changes to the client, worker or adapter were needed. This directory is an opt-in test only.

From that revision's root with this directory extracted, run

```sh
bash local/native-client-linux/run.sh
```

Use a local ARM64 Docker engine with the two image digests in run.sh already cached, Bash and bsdtar (tested from macOS). The script never pulls. Both containers run with only loopback, one CPU apiece, a 1 GiB memory limit, no capabilities, no host mounts and transient storage. The second waits on the first container's tar stream. Only the release worker, v1 fake, demo and tests reach the Debian slim container. It checks that neither python nor python3 resolves before executing the demo and native suite. The compiler image includes Python for the oracle. No real adapter, foreground access, exact bind command 8, desktop, network service or input is involved. Operation 8 in a fake RUN is a move, independent of the disabled bind command.

## What the evidence covers

evidence.txt is combined stdout and stderr. GCC 12.2 compiled C++20 and the C fake with warnings treated as errors, release -O3 then -O1 with ASan/UBSan and no sanitizer recovery. Both modes ran the original demo, native assertions and five-exchange bounds comparison. The two original bounds captures matched byte for byte. No sanitizer diagnostic was observed. The fixture kills its children and captures stderr for the cancellation marker, so this does not prove graceful exit or leak freedom.

For the additional checks, the existing test executable tees the streams between engine/client.py and another fake worker. The shell streams the original local/tests/worker/test_worker.py through the end of its check(worker) call, excluding its benchmark and subsequent tests. No new Python code is used. The full captured streams have identical SHA256 values across modes. Those hashes document the run and are not a golden requirement.

parity.cpp indexes the first 93 Python exchanges and selects 40 pairs across eight fresh native sessions. The printed IDs refer to the original Python sequence. It checks consecutive request and reply IDs, active binding references and both cancellation targets in each sequence separately. This allows for skipped invalid calls and the native client's terminal handling of uncertainty. All other bytes including sizes, budgets, generations, status, cause, verified prefix and payload are compared directly. Only native-encoded requests go to the fresh fake. C++ also checks decoded outcomes.

- 25 pairs cover failed bind, wait, absent and empty expectations, tree and BGRA hints and bytes, stale, unmet and unsupported actions, all eight operations including signed scroll and UTF-8, counts, close, rebind, delayed change and a stale second step.
- Five bind and run pairs exercise lost, late, blind, noop and fleeting outcomes with one verified step. Each uncertain result stops its client.
- Five more exchanges plus two cancel packets cover cancellation during WAIT and after dispatch during RUN. Both sides wait for the fake's waiting marker. The first session checks sticky cancellation and the second stops on uncertainty.

Release negative controls independently overwrite the first byte of the refused title and of its reply status in the oracle capture. Each comparison must fail. Trace indices and offsets are tied to this revision. If the oracle changes, review the selection before updating it. These are deterministic fixture scenarios with real process deadlines, so severe scheduling stalls can still fail a run. No Windows, real application, performance or production claim.
