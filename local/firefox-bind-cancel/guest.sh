set -eu
container=$1
guest=$2
out=$3
diagnostic=0
if test "$guest" = 2; then diagnostic=1; fi
docker exec "$container" cp "guest$guest" local/desktop-matrix/trials.sh
rc=0
docker exec -e DIAGNOSTIC=$diagnostic "$container" sh local/desktop-matrix/session.sh >"$out/$guest.jsonl" 2>"$out/$guest.txt" || rc=$?
docker cp "$container:/tmp/console" "$out/$guest.console"
exit "$rc"
