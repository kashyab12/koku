set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
dpkg-query -W pluma g++ xvfb at-spi2-core
sh platform/linux/build.sh
CC=gcc CXX=g++ sh engine/build.sh /work/out
mkdir -p local/guest
# Keep the fake fixture untouched. Only borrow Channel and Actions.
sed '/^\/\/ Private build directory/,$d' local/native-cu-client/fixture.hpp > local/guest/channel.hpp
echo '}' >>local/guest/channel.hpp
for mode in baseline guest; do
  if test "$mode" = baseline; then
    cp local/native-cu-client/client.hpp local/guest/client.hpp
    flag=0
  else
    sed -e 's/Reply bind(uint32_t pid, const Text\& title)/Reply bindGuest(uint32_t pid, const Text\& title)/' \
        -e '/wire::word(b, pid);/{n;s/word(b, 0)/word(b, MD_ALLOW_FOREGROUND)/;}' \
        local/native-cu-client/client.hpp > local/guest/client.hpp
    diff -u local/native-cu-client/client.hpp local/guest/client.hpp || test $? = 1
    flag=1
  fi
  g++ -std=c++20 -O2 -Wall -Wextra -Werror -DGUEST=$flag -Ilocal/guest local/native-client-pluma/run.cpp -o out/$mode $(pkg-config --cflags --libs atspi-2 json-glib-1.0)
done
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
fail=0
for order in 10 36 65 92; do
  mode=guest
  if test "$order" = 10; then mode=baseline; fi
  HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
  export HOME XDG_RUNTIME_DIR="$HOME"
  echo "attempt $mode $order"
  if setpriv --reuid=nobody --regid=nogroup --clear-groups timeout -k 5 90 \
    xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
      openbox >"$HOME/wm.log" 2>&1 &
      /work/out/"$1" "$2"
    ' sh "$mode" "$order"; then
    cp "$HOME/proof.png" "out/$order.png"
  else
    echo "FAIL $order"
    fail=1
  fi
done
exit "$fail"
