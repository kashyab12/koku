# Run after both cohorts. No browser or input in this control guest.
set -eu
w=$(cd "$(dirname "$0")" && pwd)
c=$(cat "$S/build/owned")
test "$(docker exec "$c" ls /sys/class/net)" = lo
docker exec "$c" mkdir /control
docker exec -i -w /control "$c" tar xf - <"$S/boot2/src.tar"
docker cp "$w/cert.c" "$c:/control/cert.c"
docker exec -w /control "$c" sh -ec '
    gcc -std=gnu11 -O2 -Wall -Wextra -Werror -ffunction-sections -fdata-sections -Wl,--gc-sections -static cert.c -o cert
    mkdir dev
    cp /bin/busybox busybox
    printf "%s\n" "/busybox mount -t devtmpfs dev /dev" "exec </dev/console >/dev/console 2>&1" "/cert && echo COMPLETE" "/busybox poweroff -f" >init
    printf "%s\n" dev busybox init cert | cpio -o -H newc >/tmp/control.cpio
    setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 90 \
        qemu-system-aarch64 -nodefaults -machine virt -cpu cortex-a72 -m 512 -accel tcg \
        -display none -serial stdio -nic none -no-reboot -kernel /boot/vmlinuz-* -initrd /tmp/control.cpio \
        -append "console=ttyAMA0 rootfstype=ramfs quiet panic=1 rdinit=/busybox -- sh /init"
' >"$S/control.log"
tr -d '\r' <"$S/control.log" | grep -x COMPLETE
