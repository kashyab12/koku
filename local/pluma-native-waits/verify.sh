set -eu
r=${1:-evidence/results}
{ awk '{print $1,$3,$2;print $1,$4,$2;print $1,$5,$2}' plan
  printf '18 native x\n57 native zq\n18 direct x\n57 direct zq\n79 cua z\n'
} | diff - "$r/order"
awk '{print $1"-"$2,0}' "$r/order" | diff - "$r/status"
while read -r n arm keys; do
  test -s "$r/$n-$arm.png"
  awk -v n="$n" -v arm="$arm" -v keys="$keys" '
  function require(ok){if(!ok){print FILENAME,FNR,"invalid",$0; bad=1;exit 1}}
  /^audit /{
    if (!a) pid=$2
    require($2>0 && (a==2*length(keys)+1 ? $2!=pid : $2==pid))
    require($0=="audit " $2 " " (live==saved?"":"*") "ledger-10.txt (~) - Pluma buffer=" live "order " n " disk=" saved "order " n " sibling intact")
    a++;next
  }
  /^TREE /{require(arm!="cua" && ($2==1 || $2==-3)); if($2==1) readok++;else stale++}
  /^(RUN|CUA) /{
    require(a==2*k+2)
    c=substr(keys,++k,1); key=(c=="!"?"Control+s":c)
    neg=(c~/^[xzq]$/)
    status=c=="x"?-1:c=="z"?-3:c=="q"?0:1
    if(arm!="cua") require(readok==k && $0=="RUN " key " status=" status " cause=0 verified=" (neg?0:1))
    else require($0=="CUA " key (neg?" stale_element_token":" ok"))
    if(!neg){if(c=="!")saved=live;else live=live c}
  }
  /^task_us /{require(++times==1 && $2>0 && a==2*length(keys)+1);us=$2}
  /^PASS /{require($0=="PASS fresh reopen " n);pass++}
  END{if(bad)exit 1;require(times==1 && pass==1 && k==length(keys) && a==2*k+2)
      print n,arm,"pass",a,"audits",stale+0,"stale reads",us,"us"}
  ' "$r/$n-$arm.log"
done <"$r/order"
