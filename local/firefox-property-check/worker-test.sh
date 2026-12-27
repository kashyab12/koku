# Run with staged files in /work. Only the translation unit before main is needed.
set -eu
{ sed '/^int32_t execute/,$d' engine/worker.cpp; echo "}"; cat; } |
    g++ -std=c++20 -O2 -Wall -Werror -ffunction-sections -Wl,--gc-sections -Iengine -x c++ - -o /tmp/worker-test
/tmp/worker-test
