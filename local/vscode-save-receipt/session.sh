set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
cd /
# Root is an in-memory initramfs. Never pass Docker mounts, devices or network.
find bin lib sbin etc usr var/lib/dbus var/cache/fontconfig dev proc sys run tmp home root work \
    \( -path dev -o -path proc -o -path sys -o -path run -o -path tmp -o -path home -o -path root \) -prune -print -o \
    \( -path usr/lib/modules -o -path usr/lib/gcc -o -path usr/share/doc -o -path usr/share/locale -o -path usr/include -o -path 'work/code.gz' -o -path work/cua.gz -o -name '*.a' \) -prune -o -print |
    cpio -o -H newc > /tmp/root.cpio
setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 2700 \
    qemu-system-aarch64 -nodefaults -machine virt -cpu cortex-a72 -smp 4 -m 5120 -accel tcg \
    -display none -serial stdio -nic none -no-reboot -kernel /boot/vmlinuz-* -initrd /tmp/root.cpio \
    -append "console=ttyAMA0 rootfstype=ramfs quiet panic=1 rdinit=/bin/sh -- /work/init.sh" > /tmp/console
tr -d '\r' </tmp/console >/tmp/output
grep -E '^(EXTENSION|Traceback|[A-Za-z]+Error:)' /tmp/output >&2 || true
grep '^{' /tmp/output
sed -n '/^PROOF$/,/^PROOFEND$/p' /tmp/output >&2
grep -qx COMPLETE /tmp/output
