#!/bin/bash
# From the pinned repository root. No mounts, downloads or persistent containers.
set -euo pipefail
build=node@sha256:94e2ee3f505eff24c7ce2b866a6df9285f9652c42c9beefd1070ec3effc13e1f
runtime=debian@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
guest() {
    docker run -i --rm --pull=never --platform linux/arm64 --network none \
        --cpus 1 --memory 1g --read-only --tmpfs /tmp:exec,size=200m --cap-drop ALL \
        --security-opt no-new-privileges --user 65534:65534 -w /tmp \
        -e CC=gcc -e CXX=g++ --entrypoint sh "$1" -ec '
        test "$(uname -m)" = aarch64 && test "$(ls /sys/class/net)" = lo || exit 1
        tar xf -
        '"$2"
}
here=local/native-client-linux
native=local/native-cu-client
COPYFILE_DISABLE=1 tar --no-xattrs -cf - include/md_driver.h include/md_exact.h \
    engine/build.sh engine/bridge.c engine/bridge.h engine/worker.cpp engine/fake.c \
    engine/client.py local/tests/worker/test_worker.py local/tests/worker/test_bounds.py \
    "$native"/*.hpp "$native"/*.cpp "$native"/*.sh "$here/parity.cpp" |
guest "$build" '
    {
        uname -sm
        cat /etc/debian_version
        g++ --version | head -1
        python3 --version
        for mode in release sanitize; do
            echo "Mode $mode"
            sh local/native-cu-client/check.sh "$mode" "$mode" --oracle
            case $mode in
                release) set -- -O3 ;;
                sanitize) set -- -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all ;;
            esac
            g++ -std=c++20 -Wall -Wextra -Werror "$@" local/native-client-linux/parity.cpp -o "$mode/parity"
            (
                cd "$mode"
                # Run the existing script through check(worker). Omit the benchmark.
                grep -qx "        check(worker)" ../local/tests/worker/test_worker.py
                sed "/^        check(worker)$/q" ../local/tests/worker/test_worker.py |
                    PYTHONPATH=../engine NATIVE_CU_ORACLE=$PWD python3 -B - "$PWD/tests" "$PWD/md_fake.so"
                ./parity
                sha256sum py.in py.out
                if test "$mode" = release; then
                    # Corrupt the refused bind title, then its status. Neither may compare equal.
                    for mutation in py.in:60 py.out:40; do
                        file=${mutation%:*}
                        cp "$file" original
                        printf X | dd of="$file" bs=1 seek="${mutation#*:}" conv=notrunc status=none
                        if ./parity >negative.log 2>&1; then exit 1; fi
                        grep -Eq "^(parity.cpp line|Incomplete or invalid exchange)" negative.log
                        mv original "$file"
                        echo "PASS rejected changed $file"
                    done
                fi
            )
        done
        cd release
    } >&2
    tar cf - demo tests worker md_fake.so
' |
guest "$runtime" '
    for name in python python3; do
        if command -v "$name"; then exit 1; fi
    done
    echo "Linux $(uname -m) native-only release, python and python3 absent"
    ./demo "$PWD"
    ./tests "$PWD"
'
