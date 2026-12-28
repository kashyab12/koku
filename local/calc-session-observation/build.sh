set -eu
c++ -Wall -Wextra -Werror -c boundary.cc
cc -std=c11 -Wall -Wextra -Werror -O2 -fexceptions -I. -Iinclude observe.c platform/linux/x11.c boundary.o -lstdc++ -o observe \
 $(pkg-config --cflags atspi-2) $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
