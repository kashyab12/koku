set -eu
id=$1
export COPYFILE_DISABLE=1
tar cf - include/md_driver.h include/md_exact.h engine/build.sh engine/bridge.c engine/bridge.h engine/worker.cpp \
  platform/linux/build.sh platform/linux/driver.c platform/linux/x11.c platform/linux/internal.h \
  local/native-cu-client/client.hpp local/native-cu-client/fixture.hpp local/native-client-pluma/session.sh local/native-client-pluma/run.cpp |
  docker exec -i "$id" tar xf -
docker exec "$id" sh local/native-client-pluma/session.sh
