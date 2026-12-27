set -eu
container=$(cat "$S/build/id")
test "$(docker exec "$container" ls /sys/class/net)" = lo
{ echo '#include <cstdlib>'; sed '/^int main()/,$d' "$S/check/engine/worker.cpp"
  cat "$w/worker.cpp"
} | docker exec -i "$container" sh -ec 'g++ -std=c++20 -O2 -Wall -Werror -Iengine -x c++ - -o /tmp/unit && /tmp/unit'
