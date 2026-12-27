# At driver root, with a new absolute output path and TMPDIR in scratch.
set -eu
here=$PWD/local/firefox-bind-cancel
out=${1:?absolute output path}
case "$out" in /*) ;; *) exit 2;; esac
mkdir "$out"
tmp=$(mktemp -d)
container=
cleanup() {
    if test -n "$container"; then docker rm -f "$container" >/dev/null; fi
    rm -rf "$tmp"
}
trap cleanup EXIT
python3 -B "$here/stage.py" "$tmp/stage"
(cd "$tmp/stage"; python3 -B "$here/../firefox-property-check/test.py") >"$out/scripted.txt"
sed -n '/^container=$(docker run/,/^docker network disconnect/p' local/desktop-matrix/run.sh >"$tmp/build"
. "$tmp/build"
test "$(docker exec "$container" ls /sys/class/net)" = lo
(cd "$tmp/stage"; COPYFILE_DISABLE=1 tar cf "$tmp/src.tar" .)
docker exec -i "$container" tar xf - <"$tmp/src.tar"
docker exec "$container" sh -ec 'sh compile.sh; sh local/desktop-matrix/session.sh' >"$out/control.log" 2>&1
docker cp "$container:/tmp/console" "$out/control.console"
sh "$here/guest.sh" "$container" 2 "$out"
python3 -B "$here/check.py" "$out" controls
for guest in 0 1; do
    sh "$here/guest.sh" "$container" "$guest" "$out"
done
python3 -B "$here/collect.py" "$out" "$out/results"
python3 -B "$here/check.py" "$out/results"
(cd "$here"; COPYFILE_DISABLE=1 tar cf "$tmp/extra.tar" extra*.sh frozen.py reuse.c)
docker exec -i "$container" tar xf - <"$tmp/extra.tar"
docker exec "$container" sh extra-build.sh >"$out/extra.log" 2>&1
