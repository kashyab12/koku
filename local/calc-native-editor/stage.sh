set -eu
id=$1
f=$(cd "$(dirname "$0")" && pwd)
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = 'none 0'
w=local/writer-logical-boundaries
c=local/calc-session-observation
send() { docker exec -i "$id" sh -c "cat >$1"; }
send binding.py < local/calc-native-model/binding.py
sed '/^def fingerprint/,$d' "$w/compare.py" | send compare.py
sed -n '/^def children/,/^def find_window/{ /^def find_window/!p; }' local/office-matrix/office.py | send office_read.py
sed -n '/^import subprocess/,/^desktop=/{ /^desktop=/!p; }
 /^x=c.CDLL/,/^def child/{ /^def child/!p; }
 /^def until/,/^def panel/{ /^def panel/!p; }' "$c/fixture.py" | send setup.py
send book.py < local/calc-workbook-reliability/book.py
sed 's/-noreset/-noreset -nolisten tcp/' "$c/session.sh" | send session.sh
send fixture.py < "$f/fixture.py"
send model.py < "$f/model.py"

send check.cc <local/calc-model-check/check.cc
send view.cc <"$f/view.cc"
send observer.cc <local/calc-native-model/observer.cc
send build.sh <"$f/build.sh"
docker exec "$id" sh build.sh
