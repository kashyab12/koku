set -eu
id=$1
out=$2
here=local/calc-workbook-reliability
mkdir "$out"
docker exec "$id" sh "$here/build.sh" >"$out/build.log" 2>&1
while read -r trial layout arm; do
    if test "$trial" = G1; then
        docker exec "$id" sh -ec 'patch -p1 <local/calc-workbook-reliability/grid.diff && sh platform/linux/build.sh' </dev/null >>"$out/build.log" 2>&1
    fi
    docker exec "$id" sh "$here/session.sh" "$trial" "$layout" "$arm" </dev/null >"$out/$trial.log" 2>&1
    docker cp "$id:/work/$trial" "$out/"
    python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(r["label"],r["stage"],r["result"],r.get("error"),r.get("probe"))' "$out/$trial/result.json"
done <"$here/schedule"
