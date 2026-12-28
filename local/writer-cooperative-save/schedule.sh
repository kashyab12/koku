set -eu
work=$1
h=local/writer-cooperative-save
id=$(cat "$work/id")
mkdir "$work/run"
for name in split suffix wrong stale primary; do
    log="$work/run/$name.log"
    if docker exec "$id" sh "$h/session.sh" "$name" >"$log" 2>&1; then
        grep '^{' "$log" >>"$work/run/results.jsonl"
    else
        grep '^{' "$log" >>"$work/run/results.jsonl" || echo "{\"case\":\"$name\",\"outcome\":\"unknown\"}" >>"$work/run/results.jsonl"
        tail -14 "$log" | cut -c1-180
        exit 1
    fi
done
docker cp "$id:/work/primary.png" "$work/run/"
