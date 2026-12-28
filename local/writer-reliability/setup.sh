set -eu
cache=$1
id=$(docker run --rm --pull=never --platform linux/arm64 --network none -d -w /work debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
echo "$id" >"$2"
docker cp "$cache/debs" "$id:/tmp/"
docker exec "$id" sh -ec '
test "$(ls /sys/class/net)" = lo
DEBIAN_FRONTEND=noninteractive apt-get --no-install-recommends -y install /tmp/debs/*.deb
'
docker cp "$cache/cua.gz" "$id:/work/"
docker cp "$cache/smoke.py" "$id:/work/"
