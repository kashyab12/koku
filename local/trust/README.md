# Pinned local worker packages

This offline reference packages one C++ worker and one adapter for an opt-in host. It changes no installed host, protocol or authorization policy. There are no production pins. The only measured pair is macOS arm64 at d334dfffa3c7af3ca7ab241e8b064b7808a2372b. The separate fake pin lives only in the test.

## Reproduce

From a checkout with that Git object, run the following on Apple silicon using Apple clang 21.0.0 (clang-2100.1.1.101), macOS SDK 26.5 and Node 24.19.0.

```sh
MAKO_THREAD_SCRATCH_DIR=$(mktemp -d)
export MAKO_THREAD_SCRATCH_DIR
sh local/trust/check.sh
rmdir "$MAKO_THREAD_SCRATCH_DIR"
```

The script extracts only the original engine, headers and macOS source into private scratch. It builds twice in distinct paths, uses a fixed fake install name, checks both builds against committed digests, exercises negative cases, launches and cleans up. A toolchain or source change may change bytes. Investigate a mismatch before reviewing any new pin. The script never refreshes pins.

## Contract

Use pack(out, workerPath, adapterPath, revision, platform, arch) from bundle.mjs on a trusted POSIX builder. Use absolute canonical paths and a new output under a private directory. Platform and arch default to Node's current target. The result is a flat directory and an independent pin. The manifest is UTF-8, exactly JSON.stringify in the key order below, with one trailing LF. Sizes are bytes. SHA-256 digests use lowercase hex. For this native build the manifest is

```json
{"schema":1,"platform":"darwin","arch":"arm64","revision":"d334dfffa3c7af3ca7ab241e8b064b7808a2372b","worker":{"name":"worker","size":52136,"sha256":"84860178c3521a891e490df63e36c87e1f19a9f6088a99861bc06f4178a2d0a9"},"adapter":{"name":"adapter.dylib","size":84976,"sha256":"256a4898bad2faca0c19ef2b2755329aaf441167c2f875e9a1c1524fbd08a93d"}}
```

The pin holds platform, arch, revision and manifestSha256 over those exact bytes. A trusted host build must select exactly one reviewed pin by platform and architecture from its own policy. Keep the pin outside the package and outside request, model and environment control. A changed manifest, older revision, alternate adapter, unknown target or missing pin must disable launch. Rotating a pin requires a trusted host update. This protects against package rollback while the host stays current. It cannot protect against rolling back the host or its policy. No trust on first use, fallback search, network fetch or signing is included.

| Target | Names | Local pins |
| --- | --- | --- |
| darwin | worker, adapter.dylib | arm64 only |
| linux | worker, adapter.so | none |
| win32 | worker.exe, adapter.dll | none |

The builder recognizes thin little-endian x64 and arm64 Mach-O, ELF and PE headers. Header checks catch common labeling errors. ELF PIE and libraries can both use ET_DYN. The trusted digest binds the exact bytes to each role. Linux and Windows have no verified builds here. Windows execution fails closed pending ACL and reparse-point checks. Do not enable more targets until tested on their OS with reviewed dependencies and pins.

## Launch boundary

* verify(bundle, pin) checks the exact three entries, expected names and canonical paths, owner, mode, link count, bounded file sizes (4096 bytes manifest, 64 MiB per binary) and descriptor identity. The verifier constructs the expected manifest from local bytes and compares it directly. No manifest field supplies a path.
* launch(bundle, pin, scratch) verifies, stages from the verified buffers, checks staged bytes and spawns a fresh child. Only MD_ADAPTER enters its environment. The working directory is private. Consume the child's pipes and handle errors and close. It cleans up on close. A crash can leave private files for the scratch owner to retire.
* For multiple launches under one policy, prepare(bundle, pin, scratch) snapshots one pin and package. Call session.launch() serially, await each close, then session.dispose() in a finally block. Each launch rechecks the staged files. Retire the session on revocation or policy change. Never replay an uncertain request. The caller owns target authorization and cancellation.
* Require private, current-user POSIX bundle and scratch directories with trusted ancestors and no additional ACL grants. The checker enforces Unix modes, ownership and canonical paths. The host must protect the scratch root, ACLs and staged names from writes throughout execution. This design trusts the current UID, OS loader, installed system dependencies and host. A hostile same-UID process can race a path-based spawn or dlopen. The helper does not sandbox native code, verify transitive libraries, configure a desktop session or establish publisher identity.

## Local measurements

December 26, 2026 on macOS 26.6.2 arm64. Both independent builds matched both pins. The real native adapter loaded and the worker refused CLOSE before binding. No desktop target opened. The isolated fake adapter (34,176 bytes) handled OPEN and one synthetic text step with a checked precondition, postcondition, verified count and 64-bit generation. All 61 fixture children completed successfully. No model or CUA comparison ran. For comparable studies the CUA reference is 0.86.1-nightly.20261225.51723782266.

| Operation | Samples | Median ms | p95 ms | Max ms |
| --- | ---: | ---: | ---: | ---: |
| Verify native package only | 200 | 0.318 | 0.753 | 3.306 |
| Fresh package stage through verified fixture exit | 30 | 330.062 | 457.673 | 505.897 |
| Recheck existing stage through verified fixture exit | 30 | 5.731 | 19.329 | 27.133 |

The first fixture launch after preparation took 274.818 ms with the original package moved away. The following pairs alternate fresh then staged. Both start a new process, read the reply and wait for exit. Fresh includes source verification, copy and cleanup. Reuse excludes one-time preparation and final disposal. The 57.6× median ratio applies only to repeated launches against a prepared fixture on this machine. It does not measure real app performance, persistent-worker calls or inference. The tests also reject replacement of the staged adapter between launches.
