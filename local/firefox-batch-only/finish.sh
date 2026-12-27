# In a disconnected builder after both guests. Never invoke Firefox here.
set -eu
docker exec -i "$container" sh -ec "$(cat "$TRACE/test.sh")" < "$TRACE/budget.cpp" > "$OUT/budget.txt" 2>&1
docker exec -i "$container" sh -ec "$(cat "$PRIOR/worker-test.sh")" < "$PRIOR/worker-test.cpp" > "$OUT/worker.txt" 2>&1
docker cp "$HERE/windows.c" "$container:/work/windows.c"
docker exec -i "$container" sh -s < "$HERE/windows.sh" > "$OUT/windows.txt" 2>&1
for group in discovery paired; do
    docker exec -i "$container" python3 -B -c "$(cat "$TRACE/proof.py")" <"$tmp/$group.console" >"$OUT/$group.proofs"
    mkdir "$OUT/$group"
    while read -r name rest; do
        docker cp "$container:/tmp/$name" "$OUT/$group/$name"
    done < "$OUT/$group.proofs"
done
