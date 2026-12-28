set -eu
w=$1
h=local/writer-paragraph-holdout
l=local/writer-layout-holdout
b=local/writer-cooperative-save
c=local/writer-clean-reopen
(cd "$h" && shasum -a 256 -c declaration.sha256)
mkdir "$w/run"
id=$(cat "$w/id")
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = "none 0"
docker exec "$id" sh -ec 'test "$(ls /sys/class/net)" = lo && test ! -e /work/local'
sh "$b/stage.sh" "$id"
patch -o "$w/run/clean.py" "$b/experiment.py" <"$c/experiment.patch"
patch -o "$w/run/original.py" "$w/run/clean.py" <"$l/experiment.patch"
patch -o "$w/run/experiment.py" "$w/run/original.py" <"$h/experiment.patch"
for file in "$w/run/experiment.py" "$c/lifecycle.py" "$h/layout.py" "$h/plan.json"; do
    docker cp "$file" "$id:/work/$b/"
done
docker exec "$id" sh -ec '
sed -i "/^def paragraphs(data):/,/^def disk(path, expected):/c\\
def paragraphs(data):\\n    from layout import inspect_xml\\n    return inspect_xml(data)[0]\\n\\ndef disk(path, expected):" local/writer-cooperative-save/audit.py
cd local/writer-logical-boundaries
sed -i "s/len(result) < 2/len(result) < 3/" observe.py
sed -i "s/len(before) <= 2/len(before) <= 3/" compare.py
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
docker exec "$id" sh -ec 'for p in /proc/[0-9]*/comm; do if test "$(cat "$p")" = soffice.bin; then exit 1; fi; done'
