set -eu
id=$1
f=$(cd "$(dirname "$0")" && pwd)
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = 'none 0'
w=local/writer-logical-boundaries
c=local/calc-session-observation
send() { docker exec -i "$id" sh -c "cat >$1"; }
sed '/^    def paragraphs/,/^def bind/{ /^def bind/!d; }
 /^def read(/,$d
 s/one, compare/one/
 /import direct/d
 s/com.sun.star.text.TextDocument/com.sun.star.sheet.SpreadsheetDocument/
 s/ and not m.isModified()//
 s/m.Text, m.RuntimeUID/m.RuntimeUID, m.URL/
 s/LibreOffice Writer/LibreOffice Calc/' "$w/observe.py" | send binding.py
sed '/^def fingerprint/,$d' "$w/compare.py" | send compare.py
sed -n '/^def children/,/^def find_window/{ /^def find_window/!p; }' local/office-matrix/office.py | send office_read.py
sed -n '/^import subprocess/,/^desktop=/{ /^desktop=/!p; }
 /^x=c.CDLL/,/^def child/{ /^def child/!p; }
 /^def until/,/^def panel/{ /^def panel/!p; }' "$c/fixture.py" | send setup.py
send book.py < local/calc-workbook-reliability/book.py
sed 's/-noreset/-noreset -nolisten tcp/' "$c/session.sh" | send session.sh
send fixture.py < "$f/fixture.py"
send model.py < "$f/model.py"

send check.cc < "$f/check.cc"
docker exec "$id" g++ -std=c++20 -Wall -Wextra -Werror -pedantic check.cc -o check
