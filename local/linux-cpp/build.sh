set -eu
here=experiments/linux-latest-benchmark
sh platform/linux/build.sh
CC=gcc CXX=g++ sh engine/build.sh bin
test -x bin/worker
cc -O2 local/linux-cpp/fixture.c $(pkg-config --cflags --libs gtk+-3.0) -o fixture
grep -qx 'python3 experiments/linux-latest-benchmark/run.py' "$here/session.sh"
sed 's|^python3 experiments/linux-latest-benchmark/run.py$|CUA_PID=$server PYTHONPATH=engine python3 -B local/linux-cpp/bench.py|' "$here/session.sh" > session.sh
sha256sum engine/worker.cpp engine/bridge.c before.so platform/linux/libmd_linux.so bin/worker cua-driver
dpkg-query -W gcc g++ at-spi2-core libgtk-3-0 xvfb openbox weston
