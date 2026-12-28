set -eu
w=$1
h=local/writer-layout-holdout
b=local/writer-cooperative-save
c=local/writer-clean-reopen
(cd "$h" && shasum -a 256 -c declaration.sha256)
mkdir "$w/run"
id=$(cat "$w/id")
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = "none 0"
docker exec "$id" sh -ec 'test "$(ls /sys/class/net)" = lo && test ! -e /work/local'
sh "$b/stage.sh" "$id"
patch -o "$w/run/original.py" "$b/experiment.py" <"$c/experiment.patch"
patch -o "$w/run/experiment.py" "$w/run/original.py" <"$h/experiment.patch"
for file in "$w/run/experiment.py" "$c/lifecycle.py" "$h/layout.py" "$h/plan.json"; do
    docker cp "$file" "$id:/work/$b/"
done
docker exec "$id" sh -ec '
cd local/writer-logical-boundaries
sed -i "/^    return before, parts/s/\])$/\], int(first[\"pages\"][\"total-pages\"]))/" observe.py
grep "return before, parts.*total-pages" observe.py
'
for name in $(python3 -c 'import sys,json;p=json.load(open(sys.argv[1]));print(*p["controls"],*p["layouts"])' "$h/plan.json"); do
    log="$w/run/$name.log"
    if docker exec "$id" sh "$b/session.sh" "$name" >"$log" 2>&1; then
        grep '^{' "$log" >>"$w/run/results.jsonl"
    else
        grep '^{' "$log" >>"$w/run/results.jsonl" || echo "{\"case\":\"$name\",\"outcome\":\"unknown\"}" >>"$w/run/results.jsonl"
        grep -v '^{' "$log" | tail -14
        exit 1
    fi
    echo "$name"
    if docker exec "$id" test -f /work/primary.png; then
        docker exec "$id" mv /work/primary.png "/work/$name.png"
        docker cp "$id:/work/$name.png" "$w/run/"
    fi
done
python3 -B "$h/test.py" "$w/run/results.jsonl"
