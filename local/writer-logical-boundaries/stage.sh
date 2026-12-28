set -eu
id=$1
test "$(docker inspect -f '{{.HostConfig.NetworkMode}} {{len .Mounts}}' "$id")" = "none 0"
h=local/writer-logical-boundaries
COPYFILE_DISABLE=1 tar -cf - local/office-matrix/office.py local/writer-fragments/probe.py local/writer-fragments/audit.py local/writer-reliability/contract.py local/writer-reliability/schedule "$h"/*.py "$h"/plan.json "$h/session.sh" | docker exec -i "$id" tar xf -
docker exec "$id" sh -ec '
test "$(ls /sys/class/net)" = lo
sed -n "/^OFFICE =/,/^def saved/{ /^def saved/!p; }
 /^def await_read/,/^def digest/{ /^def digest/!p; }
 /^def children/,/^def launch/{ /^def launch/!p; }
 /^def editor/,/^def run_trial/{ /^def run_trial/!p; }" local/office-matrix/office.py >local/writer-logical-boundaries/office_read.py
sed -n "/^def fixture/,/^def run(/{ /^def run(/!p; }" local/writer-fragments/probe.py |
 sed "/    def generation()/,/    before = generation()/d;s/win, driver/win/;s/, before=before, after=generation()//;s/t.documents/documents/" >local/writer-logical-boundaries/direct.py
'
