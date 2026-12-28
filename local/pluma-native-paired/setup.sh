set -eu
v=0.86.1-nightly.20261225.51723782266
curl -qfsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v$v/cua-driver-rs-$v-linux-arm64-binary.tar.gz" -o cua.gz
curl -qfsSL https://raw.githubusercontent.com/trycua/cua/6d0ed90e7ed372a47125dd87e5144eb5b814a46c/scripts/ci/cua-driver-live-smoke/smoke.py -o smoke.py
shasum -a256 -c <<'PINS'
b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz
94c9501d7a255bd0d14e39d602c550c9211b9ab675590e481bd0938f7fb121e6  smoke.py
PINS
docker run --pull=never -d --rm --platform linux/arm64 -w /work debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e tail -f /dev/null >id
sed 's/pluma scrot/pluma python3 scrot/' local/native-client-pluma/prepare.sh | sh -s "$(cat id)"
