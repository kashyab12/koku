BEGIN {
    order[1]=14; order[2]=27; order[3]=54; order[4]=81
    expected[14]="x"; expected[27]="zqes!lb!"; expected[54]="zqwn!hb!"; expected[81]="zqes!hb!"
}
/^FAIL|^STOP/ { bad=1 }
/^attempt / {
    n=$3
    if (n!=order[++attempt] || attempt!=passed+1) bad=1
    keys=prefix=saved=""
    audits=0
}
/^RUN / {
    key=$2=="Control+s"?"!":$2
    keys=keys key
    status=key=="x"?-1:key=="z"?-3:key=="q"?0:1
    if ($3!="status=" status || $4!="cause=0" || $5!="verified=" (status==1?1:0)) bad=1
    if (status==1) {
        if (key=="!") saved=prefix
        else prefix=prefix key
    }
}
/^audit / {
    audits++
    if (audits==1) pid=$2
    if ($3!=(prefix==saved?"":"*") "ledger-10.txt" || $7!="buffer=" prefix "order" || $8!=n ||
        $9!="disk=" saved "order" || $10!=n || $11!="sibling" || $12!="intact") bad=1
    last=$2
}
/^PASS fresh reopen / {
    if ($4!=n || last==pid || keys!=expected[n] || audits!=2+2*length(keys)) bad=1
    passed++
}
END {
    if (bad || passed!=4 || attempt!=4) exit 1
    print "Verified all four attempts including keys, receipts, audits and new PIDs"
}
