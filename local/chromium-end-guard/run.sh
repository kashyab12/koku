set -eu
w=$(cd "$(dirname "$0")" && pwd)
c=$(cat "$S/build/owned")
test "$(docker exec "$c" ls /sys/class/net)" = lo
python3 -B "$w/stage.py" "$S/fixture" "$@"
(cd "$S/fixture" && COPYFILE_DISABLE=1 tar cf "$S/src.tar" .)
docker exec -i "$c" tar xf - < "$S/src.tar"
status=0
docker exec "$c" sh local/chromium-matrix/session.sh >"$S/rows" 2>"$S/session.log" || status=$?
docker cp "$c:/tmp/console" "$S/console"
python3 -B local/chromium-dialog-reliability/extract.py "$S/console" "$S/results"
exit "$status"
