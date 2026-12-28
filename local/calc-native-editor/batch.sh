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
for n in 1 2 3; do
    grep -qx 'DISK unchanged' "$w/$n.log"
    grep -qx 'REFUSED url reader inode xid uid' "$w/$n.log"
    grep -qx "REFUSED view title pid path uri" "$w/$n.log"
    grep '^READ' "local/calc-model-check/results/$n.log" | cut -f1-24,27- >"$w/reference"
    grep '^READ' "$w/$n.log" | cut -f1-24,27- | diff "$w/reference" -
    diff "local/calc-model-check/results/$n.txt" "$w/$n.txt"
done
