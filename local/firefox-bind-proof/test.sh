set -eu
test "$(ls /sys/class/net)" = lo
{ echo '#include <cstdlib>'; sed '/^int main()/,$d' engine/worker.cpp; cat; } |
    g++ -std=c++20 -O2 -Wall -Wextra -Werror -Iengine -x c++ - -o /tmp/budget
/tmp/budget
