set -eu
id=$1
nonce=$2
h=local/writer-fragments
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = "none 0"
docker cp "$h" "$id:/work/local/"
for case in primary split suffix small large; do
    docker exec "$id" sh "$h/session.sh" "$case" "$nonce" >"$3/$case.log"
    grep '^{' "$3/$case.log"
done
docker cp "$id:/work/primary.png" "$3/primary.png"
