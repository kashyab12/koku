set -eu
w=$(cd "$(dirname "$0")" && pwd)
c=$(cat "$S/build/owned")
test "$(docker exec "$c" ls /sys/class/net)" = lo
d="$S/read"
mkdir "$d"
python3 -B local/chromium-end-guard/stage.py "$d/fixture" detail
python3 -B local/chromium-end-renewal/stage.py "$d/fixture"
python3 -B local/chromium-renewal-transfer/stage.py "$d/fixture" boundary
python3 -B "$w/stage.py" "$d/fixture"
(cd "$d/fixture" && COPYFILE_DISABLE=1 tar cf "$d/src.tar" .)
docker exec -i "$c" tar xf - < "$d/src.tar"
status=0
docker exec "$c" sh local/chromium-matrix/session.sh >"$d/rows" 2>"$d/session.log" || status=$?
docker cp "$c:/tmp/console" "$d/console"
python3 -B local/chromium-dialog-reliability/extract.py "$d/console" "$d/results"
exit "$status"
