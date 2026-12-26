set -eu
here=experiments/linux-latest-benchmark
study=local/linux-efficiency
sh platform/linux/build.sh
cc -O2 "$here/fixture.c" $(pkg-config --cflags --libs gtk+-3.0) -o fixture
cc -O2 -Wall -Wextra -Werror -shared -fPIC -Iinclude -Iplatform/linux "$study/events.c" \
    -o events.so -Wl,--no-as-needed $(pkg-config --cflags --libs gio-2.0) -ldl
# Compose only in the disconnected container. Fail if the upstream seams move.
grep -q '^with socket.socket' "$here/adapter.py"
grep -q '^presses = 0' "$here/run.py"
grep -q '^python3 experiments/linux-latest-benchmark/run.py' "$here/session.sh"
{
    sed '/^with socket.socket/,$d' "$here/adapter.py"
    cat "$study/adapter.py"
    sed -n '/^with socket.socket/,$p' "$here/adapter.py"
} > server.py
sed 's|^python3 experiments/linux-latest-benchmark/run.py|CUA_PID=$server python3 study.py|' "$here/session.sh" > session.sh
sed '/^presses = 0/,$d;
/^checked(md("bind"/i bind_start = clock()
/^window, = result/i md_bound = clock()
/^window, = result/a cua_bound = clock()
 s|experiments/linux-latest-benchmark/adapter.py|server.py|;
    s|stdout=-1, env=env|stdout=-1, env=dict(os.environ, LD_PRELOAD="/work/events.so")|' "$here/run.py" > study.py
cat "$study/measure.py" >> study.py
