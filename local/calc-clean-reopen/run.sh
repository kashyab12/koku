set -eu
w=$1
mode=$2
f=local/calc-clean-reopen
id=$(cat "$w/id")
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = 'none 0'
mkdir "$w/$mode"
case "$mode" in
probe) nonce=N00001a; src=probe.py ;;
first) nonce=N76543d; src=fixture.py ;;
second) nonce=N98765e; src=fixture.py ;;
*) exit 2 ;;
esac
sh local/calc-save-reopen/stage.sh "$id"
docker exec -i "$id" sh -c 'cat > lifecycle.py' < "$f/lifecycle.py"
docker exec -i "$id" sh -c 'cat > fixture.py' < "$f/$src"
docker exec "$id" sed -i "s/N123abc/$nonce/" setup.py
if test "$mode" != probe; then
    sh "$f/build.sh" "$id" "$mode"
fi
shasum -a 256 "$f"/*.py "$f"/*.sh "$f"/plan.txt >"$w/$mode/declaration.sha256"
docker exec "$id" sh session.sh >"$w/$mode/run.log" 2>&1
if test "$mode" != probe; then
    home=$(head -1 "$w/$mode/run.log")
    case "$home" in /tmp/tmp.*) ;; *) exit 1 ;; esac
    for file in pending.png commit.png reopen.png order.ods sibling.ods; do
        docker cp "$id:$home/$file" "$w/$mode/$file"
    done
    grep -qx PASS "$w/$mode/run.log"
fi
