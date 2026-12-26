set -eu
test "$(ls /sys/class/net)" = lo
export MD_LINUX_PIPELINE=1 MD_LINUX_LAYOUT=1 MD_LINUX_ROLE_HINTS=1
# Reuse the benchmark functions with two workers and the same independent oracle.
sed '/^if not __debug__:/,$d' local/linux-cpp/bench.py > paired.py
cat local/gtk-cpu/paired.py >> paired.py
sed 's|local/linux-cpp/bench.py|paired.py|' session.sh > paired-session.sh
mkdir results/layout
series() {
    for run in 1 2 3; do
        ROUND=$run GDK_BACKEND=$1 MD_LINUX_LAYOUT=$2 RESULTS=$3 timeout 120 \
            xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh paired-session.sh
    done
}
series x11 1 results
series wayland 0 results
series wayland 1 results/layout
