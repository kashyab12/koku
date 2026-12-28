set -eu
p=local/pluma-native-paired
id=$(cat id)
docker exec "$id" sh -ec 'test "$(ls /sys/class/net)" = lo'
COPYFILE_DISABLE=1 tar cf - include engine platform local/native-client-pluma/run.cpp local/native-cu-client "$p" cua.gz smoke.py | docker exec -i "$id" tar xf -
docker exec "$id" sh "$p/build.sh"
