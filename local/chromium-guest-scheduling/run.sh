set -eu
w=$(cd "$(dirname "$0")" && pwd)
(cd "$w" && shasum -a 256 -c frozen.sha256)
mkdir "$S/started" "$w/results"
cleanup() {
    if test -s "$S/build/owned"; then docker rm -f "$(cat "$S/build/owned")"; fi
}
trap cleanup EXIT
sh local/chromium-dialog-reliability/prepare.sh
c=$(cat "$S/build/id")
test "$c" = "$(cat "$S/build/owned")"
test "$(docker exec "$c" ls /sys/class/net)" = lo
for boot in 1 2 3 4; do
    d=$S/boot$boot
    r=$w/results/boot$boot
    mkdir "$d" "$r"
    python3 -B "$w/stage.py" "$d/fixture" "$boot" > "$r/stage.txt"
    (cd "$d/fixture" && COPYFILE_DISABLE=1 tar cf "$d/src.tar" .)
    docker exec -i "$c" tar xf - < "$d/src.tar"
    status=0
    docker exec "$c" sh -ec 'rm -f /tmp/console; dpkg-query -W "linux-image-*-cloud-arm64"; sh local/chromium-matrix/session.sh >/dev/null' >"$r/session.log" 2>&1 || status=$?
    docker cp "$c:/tmp/console" "$r/console"
    echo "$status" > "$r/exit"
    echo "boot $boot exit $status"
    test "$status" = 0
done
