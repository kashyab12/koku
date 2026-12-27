set -eu
id=$(cat builder)
COPYFILE_DISABLE=1 tar cf - controller.js permit.js readback.js observer.js client.py tasks.py verify.py init.sh trials.sh session.sh | docker exec -i "$id" tar xf -
docker exec "$id" sh session.sh
