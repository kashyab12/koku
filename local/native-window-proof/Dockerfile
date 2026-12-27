FROM debian:bookworm-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential pkg-config libgtk-3-dev libatspi2.0-dev libjson-glib-dev \
    libxcb-res0-dev libxcb-composite0-dev libxcb-keysyms1-dev python3-pyatspi \
    python3-xlib python3-gi dbus-x11 x11-utils xvfb xauth at-spi2-core zenity
