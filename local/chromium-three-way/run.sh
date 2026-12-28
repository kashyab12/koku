set -eu
w=$(cd "$(dirname "$0")" && pwd)
c=$(cat "$S/build/owned")
test "$(docker exec "$c" ls /sys/class/net)" = lo
mkdir "$S/started"
(cd "$w" && shasum -a 256 -c frozen.sha256)
for boot in 1 2 3 4; do
    d=$S/boot$boot
    mkdir "$d"
    python3 -B "$w/stage.py" "$d/fixture" "$boot" >"$d/stage.txt"
    (cd "$d/fixture" && COPYFILE_DISABLE=1 tar cf "$d/src.tar" .)
    docker exec -i "$c" tar xf - < "$d/src.tar"
    docker exec "$c" sh -ec 'rm -f /tmp/console; dpkg-query -W "linux-image-*-cloud-arm64"; sh local/chromium-matrix/session.sh >/dev/null' >"$d/session.log" 2>&1 || {
        docker cp "$c:/tmp/console" "$d/console"
        exit 1
    }
    docker cp "$c:/tmp/console" "$d/console"
done
