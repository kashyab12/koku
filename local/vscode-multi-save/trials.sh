set -eu
test "$(ls /sys/class/net)" = lo
touch /work/disposable
export SHELL=/bin/sh GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
for PROFILE in ${PROFILES:-normal stale disconnect}; do
  export PROFILE
  export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
  export XDG_RUNTIME_DIR="$HOME"
  setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 750 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
      export ACCESSIBILITY_ENABLED=1
      dbus-send --session --print-reply --dest=org.a11y.Bus /org/a11y/bus org.freedesktop.DBus.Properties.Set string:org.a11y.Status string:IsEnabled variant:boolean:true
      openbox >"$HOME/wm.log" 2>&1 &
      python3 -B tasks.py >"$HOME/result" 2>"$HOME/trace"
  ' >&2 || true
  grep -E '^(Traceback|[A-Za-z]+Error:)' "$HOME/trace" || true
  if test -s "$HOME/result"; then cat "$HOME/result"
  else printf '{"profile":"%s","failure":"session failed","state":"unknown"}\n' "$PROFILE"; fi
  if test -f "$HOME/proof.png"; then
    echo PROOF
    base64 "$HOME/proof.png"
    echo PROOFEND
  fi
done
