set -eu
w=$(cd "$(dirname "$0")" && pwd)
container=$(cat "$S/build/id")
test "$(docker exec "$container" ls /sys/class/net)" = lo
boots="0 1"
out="$S/native"
mkdir "$out"
python3 -B "$w/stage_case.py" "$out/src"
cd "$out/src"
COPYFILE_DISABLE=1 tar --no-xattrs -cf "$out/src.tar" .
docker exec -i "$container" tar xf - < "$out/src.tar"
for guest in $boots; do
    docker exec "$container" cp "guest$guest" local/desktop-matrix/trials.sh
    docker exec -e DIAGNOSTIC=0 "$container" sh local/desktop-matrix/session.sh >"$out/$guest.jsonl" 2>"$out/$guest.txt" || echo "incomplete guest $guest" >&2
    docker cp "$container:/tmp/console" "$out/$guest.console"
    docker exec "$container" rm /tmp/console
done
