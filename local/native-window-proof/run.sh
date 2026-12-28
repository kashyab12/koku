#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
proof=local/native-window-proof
image=$(docker build -q -f "$proof/Dockerfile" "$proof")
export COPYFILE_DISABLE=1
tar cf - "$proof" include engine/build.sh engine/build_linux_exact.sh engine/bridge.c engine/bridge.h engine/worker.cpp \
  engine/linux_fixture.patch engine/linux_exact.c engine/exact_fixture.c local/tests/worker/test_linux_exact.py engine/client.py \
  platform/linux/driver.c platform/linux/internal.h platform/linux/x11.c |
docker run --rm -i --network none --user 65534:65534 --tmpfs /tmp:exec \
  -e HOME=/tmp -e GDK_BACKEND=x11 -e GSETTINGS_BACKEND=memory -e PRIVATE_WINDOW_PROOF=1 \
  "$image" timeout 90 sh -ec '
    cd /tmp
    tar xf -
    CC=gcc CXX=g++ sh engine/build.sh out
    sh engine/build_linux_exact.sh out --fixture
    xvfb-run -a dbus-run-session -- env PYTHONPATH=engine python3 local/native-window-proof/probe.py zenity
    xvfb-run -a dbus-run-session -- env PYTHONPATH=engine python3 local/native-window-proof/probe.py ambiguous
    cc -std=c11 -Wall -Wextra -Werror -O2 -Iinclude -Iplatform/linux -DMD_COOPERATING_FIXTURE \
      out/fixture-driver.c local/native-window-proof/direct.c -o out/direct \
      $(pkg-config --cflags atspi-2) \
      $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
    xvfb-run -a dbus-run-session -- env PYTHONPATH=engine python3 local/native-window-proof/gap.py
    xvfb-run -a dbus-run-session -- env PYTHONPATH=engine python3 local/tests/worker/test_linux_exact.py out
  '
