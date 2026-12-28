set -eu
id=$1
f=local/calc-save-reopen
c=local/calc-model-check
sh "$c/stage.sh" "$id"
send() { docker exec -i "$id" sh -c "cat >$1"; }
sed '/^enum class Result/,$d; /^struct Request {/,/^};/d' "$c/check.cc" | send records.hh
sed '/^other =/,$d; s/home\/file.stem/home\/(file.stem+pipe)/' "$c/fixture.py" | send launcher.py
for src in gate.cc audit.py fixture.py; do send "$src" <"$f/$src"; done
docker exec "$id" g++ -std=c++20 -Wall -Wextra -Werror -pedantic gate.cc -o gate
