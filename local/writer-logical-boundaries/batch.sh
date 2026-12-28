set -eu
h=local/writer-logical-boundaries
work=$1
test ! -e "$work/id" && test ! -e "$work/results.jsonl" || exit 2
trap 'if test -s "$work/id"; then docker rm -f "$(cat "$work/id")" >/dev/null; fi' EXIT
sed '/docker cp .*cua/,$d' local/writer-reliability/setup.sh >"$work/setup.sh"
sh "$work/setup.sh" "$work" "$work/id" >"$work/install.log" 2>&1
id=$(cat "$work/id")
sh "$h/stage.sh" "$id"
for case in primary split suffix small large; do
    if docker exec "$id" sh "$h/session.sh" "$case" >"$work/$case.log" 2>&1 &&
       grep '^{' "$work/$case.log" >>"$work/results.jsonl"; then
        if test "$case" = primary; then docker cp "$id:/work/primary.png" "$work/"; fi
    else
        printf '{"case":"%s","failed":true}\n' "$case" >>"$work/results.jsonl"
    fi
done
python3 -B "$h/test.py" "$work/results.jsonl"
