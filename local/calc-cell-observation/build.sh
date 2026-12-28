set -eu
cc -std=c11 -Wall -Wextra -Werror -O2 -I. -Iinclude observe.c platform/linux/x11.c -o observe \
 $(pkg-config --cflags atspi-2) $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
