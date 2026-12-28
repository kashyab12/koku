# From the driver root, give a new scratch path outside the checkout.
set -eu
work=$1
mkdir "$work"
here=local/calc-workbook-reliability
writer=local/writer-reliability
(cd "$here" && shasum -a 256 -c declaration.sha256)
cp "$writer/fetch.py" "$work/"
cat "$writer/packages" "$here/extra" >"$work/packages"
python3 "$work/fetch.py" "$work/cache"
trap 'if test -s "$work/id"; then docker rm -f "$(cat "$work/id")"; fi' EXIT
sh "$writer/setup.sh" "$work/cache" "$work/id" >"$work/setup.log" 2>&1
id=$(cat "$work/id")
COPYFILE_DISABLE=1 tar -cf "$work/input.tar" include/md_driver.h include/md_exact.h platform/linux/driver.c \
    platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh \
    engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py \
    local/app-holdout/holdout.py local/office-matrix/close.c local/office-matrix/office.py \
    local/office-matrix/session.sh "$here"/trial.py "$here"/book.py "$here"/grid.diff "$here"/build.sh "$here"/session.sh
docker exec -i "$id" tar xf - <"$work/input.tar"
sh "$here/batch.sh" "$id" "$work/evidence"
