set -eu
id=$1
mode=$2
case "$mode" in
first) grid='s/N123ab/N76543/g;s/198/71/g;s/204/77/g' ;;
second) grid='s/N123ab/N98765/g;s/198/104/g;s/204/110/g' ;;
*) exit 2 ;;
esac
docker exec "$id" sed -i "$grid" records.hh gate.cc
docker exec "$id" g++ -std=c++20 -Wall -Wextra -Werror -pedantic gate.cc -o gate
