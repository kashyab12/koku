# Supply the extracted calc-native-model results and the fresh work directory.
set -eu
for n in 1 2 3; do
    grep '^READ' "$1/$n.log" | cut -f1-24,27- >"$2/previous"
    grep '^READ' "$2/$n.log" | cut -f1-24,27- | diff "$2/previous" -
    diff "$1/$n.txt" "$2/$n.txt"
done
