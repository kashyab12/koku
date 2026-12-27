set -eu
c++ -std=c++20 -Wall -Wextra -Wno-missing-field-initializers -O2 stream.cpp -o stream $(pkg-config --cflags --libs libpipewire-0.3 libdrm vulkan)
c++ -std=c++20 -Wall -Wextra -O2 check.cpp -o check $(pkg-config --cflags libpipewire-0.3 libdrm)
