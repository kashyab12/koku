set -eu
c=$(docker run -d --rm --platform linux/arm64 -w /work \
    debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null)
docker exec -i "$c" sh < experiments/linux-latest-benchmark/install.sh
docker exec "$c" apt-get install -y --no-install-recommends clang xz-utils
docker network disconnect bridge "$c"
