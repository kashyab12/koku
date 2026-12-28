#!/bin/sh
set -eu
verify=$(dirname "$0")/verify.awk
log=${1:?session log}
awk -f "$verify" "$log"
reject() {
    if awk "$1" "$log" | awk -f "$verify"; then
        echo "Unexpected acceptance of $2" >&2
        exit 1
    fi
    echo "Rejected $2"
}
reject '/^RUN x / { $3="status=1" } 1' "missing refusal"
reject '/^RUN z / { $5="verified=1" } 1' "verified stale input"
reject '/^RUN q / { $3="status=-2" } 1' "unknown delivery"
reject '/^audit / { $7="buffer=wrong" } 1' "wrong buffer"
reject '/^audit / { $9="disk=wrong" } 1' "wrong disk"
reject '/^audit / { $12="changed" } 1' "sibling change"
reject '/^audit / { $2=123 } 1' "same PID on reopen"
reject '/^RUN Control\+s / { print } 1' "duplicate save"
