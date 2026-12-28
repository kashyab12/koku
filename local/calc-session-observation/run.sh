# From the pinned driver root, after extracting this folder.
set -eu
w=$1
mkdir "$w"
f=local/calc-session-observation
writer=local/writer-reliability
calc=local/calc-workbook-reliability
cat "$writer/packages" "$calc/extra" >"$w/packages"
# Only the pinned Debian dependencies. Do not download CUA.
sed 's/pool.map(fetch, files)/pool.map(fetch, files[2:])/' "$writer/fetch.py" >"$w/fetch.py"
python3 "$w/fetch.py" "$w/cache"
sed '/cache\/cua/,$d' "$writer/setup.sh" >"$w/boot"
trap 'if test -s "$w/id"; then docker rm -f "$(cat "$w/id")"; fi' EXIT
sh "$w/boot" "$w/cache" "$w/id" >"$w/setup.log" 2>&1
I=$(cat "$w/id")
COPYFILE_DISABLE=1 tar cf "$w/source.tar" include/md_driver.h include/md_exact.h platform/linux/driver.c platform/linux/internal.h platform/linux/x11.c
docker exec -i "$I" tar xf - <"$w/source.tar"
docker cp "$calc/book.py" "$I:/work/"
for file in observe.c boundary.cc fixture.py session.sh build.sh; do docker cp "$f/$file" "$I:/work/"; done
docker exec "$I" sh build.sh
out=$w/results
mkdir "$out"
for n in cold warm1 warm2 warm3; do
 flags=''
 case $n in warm1|warm3) flags="-e REVERSE=1";; esac
 if test "$n" = cold; then flags='-e COLD=1'; fi
 docker exec $flags "$I" sh session.sh >"$out/$n" 2>&1
 home=$(head -1 "$out/$n")
 mkdir "$out/$n-images"
 for phase in idle editing commit first second home other dialog; do
    docker cp "$I:$home/$phase.png" "$out/$n-images/"
 done
done
mkdir "$out/solo"
for n in cold warm1 warm2 warm3; do
 flags=''
 if test "$n" = cold; then flags='-e COLD=1'; fi
 for arm in session fresh; do
    docker exec $flags -e ONLY="$arm" "$I" sh session.sh >>"$out/solo/$n" 2>&1
 done
done
result=0
for folder in "$out" "$out/solo"; do
 python3 "$f/check.py" "$folder" || result=1
done
exit "$result"
