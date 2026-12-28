set -eu
work=$1
h=local/writer-cooperative-save
test ! -e "$work/id" && test ! -e "$work/run" || exit 2
trap 'if test -s "$work/id"; then docker rm -f "$(cat "$work/id")" >/dev/null; fi' EXIT
sed '/docker cp .*cua/,$d' local/writer-reliability/setup.sh >"$work/setup.sh"
sh "$work/setup.sh" "$work" "$work/id" >"$work/install.log" 2>&1
sh "$h/stage.sh" "$(cat "$work/id")"
sh "$h/schedule.sh" "$work"
python3 -B "$h/test.py" "$work/run/results.jsonl"
