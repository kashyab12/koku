set -eu
apt-get update
apt-get install -y --no-install-recommends build-essential pkg-config libgtk-3-dev \
 libatspi2.0-dev libxcb-composite0-dev libxcb-res0-dev libxcb-keysyms1-dev \
 libjson-glib-dev dbus-x11 at-spi2-core xvfb xauth weston python3-pil libxtst6 openbox
