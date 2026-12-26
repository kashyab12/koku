# Sourced by isolated.sh after the container has been disconnected and built.
docker exec "$c" sh -ec '
    test "$(uname -m)" = aarch64
    cd platform/linux
    # Counterfactual: block after each async read, with identical calls and checks.
    sed "/s->cancel, receive, read);/a\\
    while (batch->pending) g_main_context_iteration(s->context, TRUE);
    " driver.c > serial.c
    grep -q "while (batch->pending) g_main" serial.c
    sed "s/driver.c/serial.c/; s/libmd_linux.so/serial.so/" build.sh | sh
'
for round in 1 2 3; do
    case $round in
        1) modes="before stable serial" ;;
        2) modes="stable serial before" ;;
        3) modes="serial before stable" ;;
    esac
    for mode in $modes; do
        for b in x11 wayland; do
            docker exec -e LOCAL_MODE="$mode" -e GDK_BACKEND="$b" "$c" xvfb-run -a \
                -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh "$here/session.sh"
            docker cp "$c:/work/$b.jsonl" "$out/$mode-$b-$round.jsonl"
            if [ "$b" = x11 ]; then docker cp "$c:/tmp/fixture.png" "$out/fixture.png"; fi
        done
    done
done
python3 local/linux/convert.py "$out"
