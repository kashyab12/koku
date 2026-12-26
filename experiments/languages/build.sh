#!/bin/sh
set -eu
cd "$(dirname "$0")"
out=$1
mkdir -p "$out/src"
cp *.blood "$out/src/"
(cd "$out/src" && blood build kernels --release --opt 3 --emit staticlib --emit-header kernels.h -o blood.a)
clang -O3 -Wall -Wextra -Werror -I../../include -c runner.m -o "$out/runner.o"
clang++ -O3 -std=c++17 -I../../include -c kernels.cpp -o "$out/cpp.o"
rustc --edition=2021 -C opt-level=3 -C panic=abort --crate-type=staticlib kernels.rs -o "$out/rust.a"
swiftc -O -whole-module-optimization -parse-as-library -import-objc-header ../../include/md_driver.h \
    -emit-object kernels.swift -o "$out/swift.o"
cd "$out"
for input in cpp.o rust.a src/blood.a; do
    name=$(basename "$input")
    clang runner.o "$input" -framework AppKit -Wl,-dead_strip -o "${name%.*}"
done
swiftc runner.o swift.o -framework AppKit -Xlinker -dead_strip -o swift
