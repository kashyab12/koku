set -eu
test ! -e boot1.jsonl && test ! -e boot2.jsonl || exit 2
for n in 1 2; do
  echo "starting boot $n"
  status=0
  sh run.sh >"boot$n.jsonl" 2>"boot$n.log" || status=$?
  echo "boot $n exit $status" >>boots.txt
  python3 -B proof.py "boot$n.log" "boot$n"
done
