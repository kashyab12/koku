# Only inside run.sh's disconnected, disposable Debian container.
set -eu
test -f /.dockerenv && test "$PWD" = /work || exit 2
test "$(ls /sys/class/net)" = lo
sha256sum -c >&2 <<'HASHES'
b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz
94c9501d7a255bd0d14e39d602c550c9211b9ab675590e481bd0938f7fb121e6  smoke.py
445465a43bd2ffaec09877f4ed46385065632a4683c2806cc6211cc73c110024  electron.zip
HASHES
tar xzf cua.gz
test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
sh platform/linux/build.sh >&2
CC=gcc CXX=g++ sh engine/build.sh /work/out >&2
unzip -oq electron.zip -d electron
dpkg-query -W chromium >&2
cd /
# Root is an in-memory initramfs. Never pass Docker mounts, devices or network.
find bin lib sbin etc usr var/lib/dbus var/cache/fontconfig dev proc sys run tmp home root work \
    \( -path dev -o -path proc -o -path sys -o -path run -o -path tmp -o -path home -o -path root \) -prune -print -o \
    \( -path usr/lib/modules -o -path usr/lib/gcc -o -path usr/share/doc -o -path usr/share/locale -o -path usr/include -o -path 'work/*.zip' -o -path work/cua.gz -o -name '*.a' \) -prune -o -print |
    cpio -o -H newc > /tmp/root.cpio
setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 1800 \
    qemu-system-aarch64 -nodefaults -machine virt -cpu cortex-a72 -smp 4 -m 4096 -accel tcg \
    -display none -serial stdio -nic none -no-reboot -kernel /boot/vmlinuz-* -initrd /tmp/root.cpio \
    -append 'console=ttyAMA0 rootfstype=ramfs quiet panic=1 rdinit=/bin/sh -- /work/local/chromium-matrix/init.sh' > /tmp/console
tr -d '\r' </tmp/console >/tmp/output
grep -qx COMPLETE /tmp/output || { tail /tmp/output >&2; exit 1; }
grep '^{' /tmp/output
