# From pinned driver root, TMPDIR inside scratch. Supply a fresh absolute path.
set -eu
here=$PWD/local/firefox-reconcile
out=${1:?output}
case "$out" in /*) ;; *) exit 2;; esac
mkdir "$out"
tmp=$(mktemp -d)
container=
cleanup() {
    if test -n "$container"; then docker rm -f "$container" >/dev/null; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
python3 -B "$here/test.py"
python3 -B "$here/stage.py" "$tmp/stage"
sed -n '/^container=$(docker run/,/^docker network disconnect/p' local/desktop-matrix/run.sh >"$tmp/build"
. "$tmp/build"
test "$(docker exec "$container" ls /sys/class/net)" = lo
(cd "$tmp/stage"; COPYFILE_DISABLE=1 tar cf "$tmp/src.tar" .)
docker exec -i "$container" tar xf - <"$tmp/src.tar"
rc=0
docker exec -e DIAGNOSTIC=0 "$container" sh local/desktop-matrix/session.sh >"$out/0.jsonl" 2>"$out/0.txt" || rc=$?
docker cp "$container:/tmp/console" "$out/0.console"
test "$rc" = 0
sed 's/range(3)/range(1)/' local/firefox-bind-cancel/collect.py >"$tmp/collect.py"
python3 -B "$tmp/collect.py" "$out" "$out/results"
cp "$here/stage.py" "$here/verify.py" "$out/"
python3 -B "$out/verify.py"
