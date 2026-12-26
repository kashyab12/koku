set -eu
docker cp "$c:/work/build.txt" "$out/build.txt"
COPYFILE_DISABLE=1 tar cf - "$here/bench.py" "$here/session.sh" | docker exec -i "$c" tar xf -
for round in 1 2; do
    if [ "$round" = 1 ]; then order="x11 wayland"; else order="wayland x11"; fi
    for b in $order; do
        result=0
        docker exec -e GDK_BACKEND="$b" "$c" xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' \
            dbus-run-session -- sh "$here/session.sh" "$round" || result=$?
        file="$b-$round.jsonl"
        docker cp "$c:/work/$file" "$out/$file"
        if [ "$result" -ne 0 ]; then exit "$result"; fi
    done
done
