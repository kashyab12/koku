# From pinned driver root. Only the host fetches checksum-pinned archives.
set -eu
w=$1
mkdir "$w"
f=$(cd "$(dirname "$0")" && pwd)
wr=local/writer-reliability
wl=local/writer-logical-boundaries
cat "$wr/packages" "$wl/extra" local/calc-workbook-reliability/extra | sort -u >"$w/packages"
sed -e '/^packages =/d' -e 's/^packages.extend.*/packages = (h\/"packages").read_text().splitlines()/' "$wl/prepare.py" >"$w/prep.py"
python3 "$w/prep.py" "$w"
sed '/cache\/cua/,$d' "$wr/setup.sh" >"$w/boot"
sh "$w/boot" "$w" "$w/id" >"$w/setup.log" 2>&1
