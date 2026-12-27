#!/bin/sh
set -eu
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
exec </dev/console >/dev/console 2>&1
echo BOOT
mount -t tmpfs tmpfs /tmp
mkdir -p /var/lib/dbus /var/cache/fontconfig
dbus-uuidgen --ensure
mkdir -p /dev/pts /dev/shm
mount -t devpts devpts /dev/pts
mount -t tmpfs tmpfs /dev/shm
mount -t tmpfs tmpfs /run
cd /work
trap 'busybox poweroff -f' EXIT
sh local/desktop-matrix/trials.sh
for proof in /tmp/tmp.*/proof.png; do
    if test -f "$proof"; then
        echo PROOF
        base64 "$proof"
        echo PROOFEND
    fi
done
echo COMPLETE
