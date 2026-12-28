set -eu
id=$1
w=$2
for n in 1 2 3; do
    test ! -e "$w/$n.log"
    docker exec "$id" sh session.sh >"$w/$n.log" 2>&1
    home=$(head -1 "$w/$n.log")
    for phase in editing commit; do docker cp "$id:$home/$phase.png" "$w/$n-$phase.png"; done
    grep '^READ' "$w/$n.log" | docker exec -i "$id" ./check >"$w/$n.txt"
done
