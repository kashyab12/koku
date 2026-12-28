set -eu
work=$1
id=$(cat "$work/id")
h=local/writer-clean-reopen
sh local/writer-cooperative-save/stage.sh "$id"
COPYFILE_DISABLE=1 tar cf - "$h/isolate.py" "$h/lifecycle.py" "$h/probe.sh" | docker exec -i "$id" tar xf -
docker exec "$id" sh "$h/probe.sh"
