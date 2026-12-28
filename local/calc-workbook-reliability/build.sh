set -eu
test "$(uname -m)" = aarch64
dpkg-query -W libreoffice-calc >&2
sed '/^: >results.jsonl/,$d' local/office-matrix/session.sh >build
set -- writer
. ./build
