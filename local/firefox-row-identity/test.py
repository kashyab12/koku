from classify import MASK, flags, change, scope

assert MASK == 0x08011040
assert flags(None) is None
for subset in range(16):
    low = sum(1 << bit for i, bit in enumerate([12,16,27,6]) if subset & (1<<i))
    assert flags([low | 2, 0xffffffff]) == dict(zip(
        ["focused","modal","stale","defunct"], [bool(subset & (1<<i)) for i in range(4)]))
assert change([2,3],[3,4,2]) == "gain"
assert change([2,3],[3,4,5]) == "other"
assert change([2,3],[2,2,3]) == "duplicate"
assert change([],[2,3,4]) == "other"
f = [1,"frame",None]
w = [2,"document web",1]
r = [3,"entry",1]
assert scope([r,w,f],1,2) == "fixture"
assert scope([r,f],1,2) == "chrome"
assert scope([r,w,f],1,5) == "other document"
for chain in ([r,w],[r,r,f],[[3,"entry",0],f],[[3,"entry",2],f],[[3,None,1],f]):
    assert scope(chain,1,2) == "unresolved"
print("PASS masks, missing reads, deltas and reciprocal scope")
