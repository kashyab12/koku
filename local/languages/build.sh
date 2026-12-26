#!/bin/sh
set -eu
cd "$(dirname "$0")"
out=$1
native=../../platform/macos
mkdir "$out/src"
cp *.blood "$out/src"
(cd "$out/src" && blood build observe --release --opt 3 --emit staticlib --emit-header observe.h -o blood.a)
clang++ -std=c++17 -O3 -I../../include -c observe.cpp -o "$out/cpp.o"
rustc --edition=2021 -C opt-level=3 -C panic=abort --crate-type=staticlib observe.rs -o "$out/rust.a"
swiftc -O -whole-module-optimization -parse-as-library -import-objc-header ../../include/md_driver.h \
    -emit-object observe.swift -o "$out/swift.o"
# Compile the unmodified backend once. The fixture needs the private MDTarget class.
for file in "$native"/Driver.m "$native"/Capture.m "$native"/Input.m runner.m; do
    clang -std=gnu11 -O2 -Wall -Werror -fobjc-arc -mmacosx-version-min=14.2 \
        -I../../include -I"$native" -c "$file" -o "$out/$(basename "$file" .m).o"
done
cd "$out"
swiftc runner.o Driver.o Input.o Capture.o cpp.o swift.o rust.a src/blood.a \
    -framework AppKit -framework ApplicationServices -framework ScreenCaptureKit \
    -framework CoreMedia -framework CoreVideo -framework Carbon -Xlinker -dead_strip -o measure
