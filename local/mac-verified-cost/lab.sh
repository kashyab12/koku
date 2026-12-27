#!/bin/sh
set -eu
out=${MAKO_THREAD_SCRATCH_DIR:?}
sed '/if (\[cmd isEqual:@"silent"\])/a\
    if ([cmd isEqual:@"hideTwin"]) twin.renamed = YES;\
    if ([cmd isEqual:@"showTwin"]) twin.renamed = NO;
' platform/macos/Fixture.m > "$out/Lab.m"
clang -fobjc-arc -Wall -Werror -framework AppKit "$out/Lab.m" -o "$out/lab"
PYTHONPATH=.:bench python3 -B local/mac-verified-cost/negative.py
