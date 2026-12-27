# Run from staged root with a disconnected builder, an unused output prefix and driver root.
set -eu
c=$1 out=$2 driver=$3
test "$(docker exec "$c" ls /sys/class/net)" = lo
test ! -e "$out.console"
COPYFILE_DISABLE=1 tar -cf "$out.tar" .
docker exec -i "$c" tar xf - < "$out.tar"
docker exec "$c" sh local/desktop-matrix/session.sh >"$out.jsonl" 2>"$out.txt"
docker cp "$c:/tmp/console" "$out.console"
docker exec -i "$c" python3 -B -c "$(cat "$driver/local/firefox-property-check/proofs.py")" < "$out.console" >"$out.proofs"
