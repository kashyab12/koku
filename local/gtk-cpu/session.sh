set -eu
test "$(ls /sys/class/net)" = lo
test "$(uname -m)" = aarch64
sha256sum -c <<'HASH'
b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz
HASH
tar xzf cua.gz
test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
cp platform/linux/driver.c candidate.c
cp original.c platform/linux/driver.c
sh platform/linux/build.sh
mv platform/linux/libmd_linux.so before.so
cp candidate.c platform/linux/driver.c
sh local/linux-cpp/build.sh
export MD_LINUX_PIPELINE=1 MD_LINUX_LAYOUT=1 MD_LINUX_ROLE_HINTS=1
mkdir results
run() {
    MODE=$1 GDK_BACKEND=$2 ROUND=$3 timeout 120 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh session.sh
    mv result.json "${4:-results}/$1-$2-$3.json"
}
cp local/linux-cpp/bench.py bench.orig
# Trace submissions only in separate builds. Include worker reads and verification.
sed -i '/^    costs = /i\    if task == "press" and driver == "md": print("BEGIN", file=__import__("sys").stderr, flush=True)
    /^    actual = audit()/a\    if task == "press" and driver == "md": print("END", outcome, file=__import__("sys").stderr, flush=True)
    s/else 40/else 4/
    s/"capture", "read", "edit", "press", "stale", "disabled"/"press",/' local/linux-cpp/bench.py
for mode in before candidate; do
    file=candidate.c
    test "$mode" != before || file=original.c
    sed '/^    return g_dbus_connection_call_sync/i\    g_printerr("CALL %s\\n", method);
         /^    g_dbus_connection_call(/i\    g_printerr("CALL %s\\n", method);' "$file" > platform/linux/driver.c
    sh platform/linux/build.sh
    test "$mode" != before || mv platform/linux/libmd_linux.so before.so
    run "$mode" x11 0 2>"$mode.log"
    grep -E '^(BEGIN|END |CALL )' "$mode.log" > "results/$mode.trace"
done
mv bench.orig local/linux-cpp/bench.py
python3 local/gtk-cpu/extend.py
cp original.c platform/linux/driver.c
sh platform/linux/build.sh
mv platform/linux/libmd_linux.so before.so
cp candidate.c platform/linux/driver.c
sh platform/linux/build.sh
sha256sum before.so platform/linux/libmd_linux.so bin/worker > results/build.txt
for round in 1 2 3; do
    modes="before candidate"
    test "$round" != 2 || modes="candidate before"
    for mode in $modes; do
        for display in x11 wayland; do
            MD_LINUX_LAYOUT=1
            test "$display" != wayland || MD_LINUX_LAYOUT=0
            run "$mode" "$display" "$round"
        done
    done
done
MD_LINUX_LAYOUT=1
sh platform/linux/run.sh > results/native.txt
sh local/conformance/session.sh > results/smoke.jsonl
python3 local/conformance/compare.py results/smoke.jsonl
sh local/gtk-cpu/paired.sh
for round in 1 2 3; do
    run candidate wayland "$round" results/layout
done
