# Same-observation SET planning pilot

Base 7f13555fe3006fa262dc2f18aa00b325d2fc559c. The build script applies planning.patch only to temporary worker sources. Default builds and dynamic adapters keep the original worker. Only this experiment links the private fixture into the worker with MW_PLAN_FIXTURE. Its reference arm links the same bridge and fixture with planning omitted from the C++ translation unit. No new driver ABI, wire command, general exact admission or desktop access.

## Dependency and safety boundary

After the complete request is valid, compile one initial-post decision per step, bounded by 32 steps and the 1 MiB request. The plan borrows validated slots during compilation and stores only an enum per step. Each action invalidates every observation. Even the next identical selector gets a fresh precondition. A successful precondition is the sole proof consumed by a shared initial post test. All post-dispatch checks still query the provider.

The only shared case is ordinary SET on the fixture's textbox. Action, pre and post must have byte-identical role and name. Both expectations must be present and SET must request the post value. The fixture accepts at most 65,536 bytes. Pre success already proves that bound on the first value. Both probes test the same unique field with strcmp, without normalization, and an empty string is a value. Therefore for a single observation satisfying pre, post matches exactly when the expectations compare equal. Equality refuses dispatch. Otherwise post is unmet at that observation. Missing expectations, oversized post, another selector, another action or desired value, and exact bindings take the original path.

This deduction alone cannot protect against a change between observation and dispatch. The single-owner fixture checks a live pin, generation, unique resolution, replacement, value equality and cancellation again before mutation. Wait clears the pin. Silent changes can invalidate it without advancing generation. Do not apply this build flag to native drivers. The Windows pilot in local/win-action-cost/worker.patch also shares across unrelated actions. UIA query compares decoded text and revalidates the target but does not compare the observed old value at SET. Linux md_probe has role-specific semantics including focus side effects and input size validation. AX decodes NSString values and has a separate indexed mode with weaker uniqueness. None has been qualified here. A future provider needs a reviewed equivalence and fresh dispatch guard. Arbitrary races can produce different status codes if a second observation is removed. This is a bounded synthetic test, not a claim of universal transcript equivalence.

## Reproduce

From the driver root with clang, Python 3.10+ and a fresh absolute output directory. Use only the linked binaries for check.py and pilot.py. No external adapters are needed.

```sh
set -eu
out=$(mktemp -d)
p=local/cu-plan-core
for mode in release sanitize; do
    sh "$p/build.sh" "$out/$mode" "$mode"
    python3 -B "$p/check.py" "$out/$mode" > "$out/$mode.log"
    diff -u "$p/final.log" "$out/$mode.log"
    sh engine/check.sh "$out/default-$mode" "$mode"
done
python3 -B "$p/pilot.py" "$out/release" "$out/pilot.jsonl"
```

32 paired cases passed in release and ASan/UBSan. final.log lists fixture mode, expected status, cause, verified prefix, then (probe calls, actual sends) for reference and planned. Tests compare complete responses including generation, check uncertainty blocks a distinct subsequent action, and inject cancellation before dispatch and during verification. An early fixture retained a pin across generation fences, yielding stale instead of timeout for a fleeting match. Clearing it on wait fixed that case. Default engine/check.sh passed in both modes, including 483 wire replies with the original digest e46208f44a6c88e6188e35fc7bf56cc264eddfa697a5951b7a9d2a6433aefdbf.

## Shared-host component pilot

Darwin arm64, Apple clang 21.0.0, C++20 -O3, Python 3.15.2. Twelve fresh process pairs alternating reference first and planned first. Each process did eight warmups and 64 measured one-step edits alternating X and Y over 1,024 synthetic names. After every receipt an untimed TREE read independently checked the backing field and generation through a separate path from md_probe. No external UI oracle. All 1,536 measured edits and 192 warmups verified, zero failures. The collector stops on any failure without replay. Raw final.jsonl SHA256 9c5ddc4437dcec0828dd6d963d33ded2aa20f00abd71d3f6d68e75aec919a8f8.

| Inclusive p50 / p95 | Reference | Planned |
|---|---:|---:|
| RUN through verified receipt, µs | 24.875 / 35.929 | 23.250 / 34.569 |
| Launch through bind, ms | 2.965 / 3.302 | 3.064 / 3.499 |
| Worker CPU per process, ms | 3.937 / 4.298 | 3.927 / 4.280 |
| Worker peak RSS, bytes | 1589248 / 1596621 | 1589248 / 1605632 |

RUN includes Python pipe framing through decoded reply, excluding step construction. CPU and RSS use wait4 for the entire worker including startup, audits, warmups and shutdown. Both executables were 53,176 bytes. Each measured RUN used 172 pipe bytes round trip plus 107 audit bytes. Provider probe calls fell from 216 to 144 per process including warmups. Each send still resolves the target, so the fixture scanned names four versus three times per edit. These counts do not measure native RPCs.

Pooled median ratio 1.07×. Median of twelve within-pair median ratios 1.11×, nine wins and three losses. Startup regressed. No comparable CUA worker for this synthetic ABI, no native validation, no performance gate or sustained speedup claim.
