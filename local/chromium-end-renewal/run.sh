set -eu
w=$(cd "$(dirname "$0")" && pwd)
c=$(cat "$S/build/owned")
test "$(docker exec "$c" ls /sys/class/net)" = lo
a=${1:?baseline or candidate}
d=$S/$a
mkdir "$d"
python3 -B local/chromium-end-guard/stage.py "$d/fixture" detail
case $a in
baseline) python3 - "$d/fixture/local/desktop-matrix/tasks.py" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
p.write_text(p.read_text().replace("        driver.generation = reply.generation", """        if expected.startswith('Z'):
            print(reply.data, file=sys.stderr)
        driver.generation = reply.generation"""))
PY
;;
candidate) python3 -B "$w/stage.py" "$d/fixture";;
*) exit 2;;
esac
(cd "$d/fixture" && COPYFILE_DISABLE=1 tar cf "$d/src.tar" .)
docker exec -i "$c" tar xf - < "$d/src.tar"
status=0
docker exec "$c" sh local/chromium-matrix/session.sh >"$d/rows" 2>"$d/session.log" || status=$?
docker cp "$c:/tmp/console" "$d/console"
python3 -B local/chromium-dialog-reliability/extract.py "$d/console" "$d/results"
exit "$status"
