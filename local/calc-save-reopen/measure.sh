set -eu
w=$1
id=$(cat "$w/id")
f=local/calc-save-reopen
test ! -e "$w/run.log"
sh "$f/stage.sh" "$id"
shasum -a 256 "$f"/*.sh "$f"/*.py "$f"/gate.cc "$f"/plan.txt >"$w/declaration.sha256"
status=0
docker exec "$id" sh session.sh >"$w/run.log" 2>&1 || status=$?
home=$(head -1 "$w/run.log")
case "$home" in /tmp/tmp.*)
    for file in pending.png commit.png reopen.png order.ods sibling.ods; do
        if docker exec "$id" test -f "$home/$file"; then
            docker cp "$id:$home/$file" "$w/$file"
        fi
    done ;;
esac
test "$status" = 0 && grep -qx PASS "$w/run.log"
