# Separate observation after failed exit. No generator, key, store or close call.
set -eu
w=$1
id=$(cat "$w/id")
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = 'none 0'
test ! -e "$w/forensic.log"
h=$(head -1 "$w/run.log")
set -- $(awk '/^BOUND/{print $6,$11;exit}' "$w/run.log")
docker exec "$id" test ! -e "/proc/$1"
docker exec "$id" test ! -e "/proc/$2"
docker exec "$id" test ! -e "$h/.~lock.order.ods#"
docker exec -i "$id" sh -ec '
mkdir forensic
sed "/^with ZipFile/,/^x=c.CDLL/{ /^x=c.CDLL/!d; }" setup.py >forensic/setup.py
sed -i "/^path=/c path=Path(os.environ[\"SOURCE\"])/\"order.ods\"" forensic/setup.py
sed "s/<fixture.py/<forensic.py/;s/python3 -u -/PYTHONPATH=forensic:. python3 -u -/" session.sh >observe.sh
cat >forensic.py
' <local/calc-save-reopen/forensic.py
# Run from /work. Use a separate module name to prevent importing setup.py.
docker exec "$id" sh -ec '
mv forensic/setup.py forensic/source.py
sed "s/from setup import/from source import/" launcher.py >forensic/reader.py
'
docker exec -e SOURCE="$h" -e EXPECT="$(shasum -a 256 "$w/order.ods"|cut -d' ' -f1)" -e ORIGINAL="$(shasum -a 256 "$w/sibling.ods"|cut -d' ' -f1)" "$id" sh observe.sh >"$w/forensic.log" 2>&1
docker cp "$id:$(head -1 "$w/forensic.log")/reopen.png" "$w/reopen.png"
grep -qx VERIFIED "$w/forensic.log"
