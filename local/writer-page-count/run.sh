set -eu
id=$(cat "$1/id")
h=local/writer-page-count
mkdir "$h/results"
sh local/writer-logical-boundaries/stage.sh "$id"
docker cp "$h" "$id:/work/local/"
for mode in passive listen uno at plain; do
    echo "$mode"
    docker exec "$id" sh "$h/session.sh" "$mode"
    docker cp "$id:/work/$mode" "$h/results/"
    docker exec "$id" sh -ec 'for p in /proc/[0-9]*/comm; do test "$(cat "$p")" != soffice.bin; done'
done
