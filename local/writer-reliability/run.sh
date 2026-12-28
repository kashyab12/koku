set -eu
here=local/writer-reliability
out=$1
mkdir "$out"
for env in A B; do
    id=$(cat "$2/$env")
    COPYFILE_DISABLE=1 tar -cf "$out/input.tar" include/md_driver.h include/md_exact.h platform/linux/driver.c \
        platform/linux/x11.c platform/linux/internal.h platform/linux/build.sh engine/build.sh \
        engine/bridge.c engine/bridge.h engine/worker.cpp engine/client.py local/conformance/suite.py \
        local/app-holdout/holdout.py local/office-matrix/close.c local/office-matrix/office.py \
        local/office-matrix/session.sh "$here"/trial.py "$here"/contract.py "$here"/schedule "$here"/session.sh
    docker exec -i "$id" tar xf - <"$out/input.tar"
    docker exec "$id" sh "$here/session.sh" "$env" >>"$out/results.jsonl" 2>"$out/$env.log"
    docker cp "$id:/work/proofs" "$out/$env"
done
