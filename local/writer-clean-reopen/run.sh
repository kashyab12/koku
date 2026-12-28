set -eu
work=$1
h=local/writer-clean-reopen
base=local/writer-cooperative-save
(cd "$h" && shasum -a 256 -c declaration.sha256)
(cd "$base" && shasum -a 256 -c declaration.sha256)
grep -q '"gone": true, "stable":' "$work/probe.log"
mkdir "$work/prepared"
id=$(cat "$work/id")
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = "none 0"
docker exec "$id" sh -ec 'test "$(ls /sys/class/net)" = lo; test ! -e /work/primary.png'
patch -o "$work/prepared/experiment.py" "$base/experiment.py" <"$h/experiment.patch"
for file in "$work/prepared/experiment.py" "$h/lifecycle.py" "$h/saved.py"; do
    docker cp "$file" "$id:/work/$base/"
done
sh "$base/schedule.sh" "$work"
python3 -B "$h/test.py" "$work/run/results.jsonl"
