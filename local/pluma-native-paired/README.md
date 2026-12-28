# Pluma paired workflows, 2026-12-28 UTC

Native completed 6/6, CUA 6/6, both 6/6. No desktop setup, action, verification or reopen failures. No unknown deliveries or repeated keys. Before any desktop, build 1 failed because awk expanded ampersands in generated C++. Build 2 uses C++ and for the same conjunction. Both logs retained.

|Order|First|Keys (! saves)|Native|CUA|Failure stage|
|---|---|---|---|---|---|
|24|Native|en!lb!|pass|pass|none|
|73|CUA|ws!ha!|pass|pass|none|
|39|Native|ws!lb!|pass|pass|none|
|68|CUA|en!ha!|pass|pass|none|
|47|Native|es!la!|pass|pass|none|
|96|CUA|wn!hb!|pass|pass|none|

Each arm completed 36 keys including 12 saves, 84 audits and six new-PID reopens. Native had 12 stale TREE replies, two per workflow. The existing bounded read loop got a fresh tree before RUN every time. No stale edit receipts. Pluma emitted 324 GTK/GDK critical messages per CUA workflow about widget realization/window origin. None appeared on native. Raw stderr retained. CUA success means a non-error tool response plus the independent audit. It has no native verified count.

Separate controls after the pairs passed on three more desktops. Native 16 default refused x. Native 53 foreground rejected stale generation z and unmet buffer q. Each had one additional stale tree read. CUA 78 rejected a synthetic stale token. All four attempts left both files and buffers unchanged through reopen. These controls differ in scope.

## Task time only

|Order|Native ms|CUA ms|
|---|---:|---:|
|24|1762.924|800.615|
|73|1765.785|769.767|
|39|1767.865|752.879|
|68|1660.489|788.757|
|47|1841.852|772.130|
|96|1702.715|754.892|
|Median|1764.355|770.949|

Same monotonic interval from first bind through sixth audit, including observations, waits, edits and independent checks. Excludes launch, driver construction, final close and reopen. Native worker spawn has no ready handshake, CUA initializes MCP before bind. Native rebinds on title changes and coalesces generations, CUA retains a window ID and uses the Python smoke bridge. Scripted workflows on one shared guest kernel with fresh homes, displays and buses. No model, general speed or reliability inference.

## Checks

From the extracted archive root run

    shasum -a 256 -c local/pluma-native-paired/evidence/preregister
    cd local/pluma-native-paired
    sh verify.sh | diff - evidence/verified

The verifier checks receipt sequence, first lines, sibling marker, titles, PID transition and count. See evidence/run.cpp and bridge.inc for actual checks of full file bytes and AT-SPI target, focus, active window and sibling before/after each action. The sibling is the second tab in the same window. Screenshots after reopen may still show loading status. The independent observer shares AT-SPI with the drivers.

## Fresh replication

Extract into empty private scratch. Use cached ARM64 Debian digest, Docker, curl, shasum, tar and patch. Only dependency provisioning uses networking. No host mounts. CUA binary and smoke hashes match local/agent-task-metrics/session.sh. Python runs only for CUA. No command 8. Use a new plan and updated preregistration for a new experiment. Never repeat an uncertain action. The following reproduces the fixed schedule on fresh generated files.

    set -eu
    p=local/pluma-native-paired
    git -C "$DRIVER" archive f222a9f075db7d3126c0dd169d0fcf182331192c include/md_driver.h include/md_exact.h engine/build.sh engine/bridge.c engine/bridge.h engine/worker.cpp platform/linux/build.sh platform/linux/driver.c platform/linux/x11.c platform/linux/internal.h local/native-cu-client/client.hpp local/native-cu-client/fixture.hpp local/native-client-pluma/run.cpp local/native-client-pluma/prepare.sh local/native-client-pluma/session.sh local/native-client-pluma/send.sh local/native-pluma-opt-in/changes.patch | tar xf -
    patch -p1 <local/native-pluma-opt-in/changes.patch
    trap 'if test -s id; then docker stop "$(cat id)" >/dev/null; fi' EXIT
    sh "$p/setup.sh" >setup.log 2>&1
    sh "$p/send.sh" >build.log 2>&1
    rc=0
    docker exec -i "$(cat id)" sh -s <"$p/session.sh" || rc=$?
    docker cp "$(cat id)":/work/results results
    (cd "$p" && sh verify.sh ../../results)
    exit "$rc"

DRIVER is the public repository path. Debian package mirrors may change. The wrapper above combines individual commands used here. Only archived checks were repeated.
