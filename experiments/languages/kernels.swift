@_cdecl("tiles")
public func tiles(_ a: UnsafePointer<UInt32>, _ na: Int, _ b: UnsafePointer<UInt32>, _ nb: Int,
                  _ width: Int, _ mask: UnsafeMutablePointer<UInt32>, _ count: Int) {
    var base = 0
    for i in 0..<count {
        var delta: UInt32 = 0
        for y in 0..<32 {
            let row = base &+ y &* width
            let left = a + row, right = b + row
            for x in 0..<32 {
                delta |= left[x] ^ right[x]
            }
        }
        mask[i] = delta == 0 ? 0 : 1
        base &+= 32
        if base % width == 0 { base &+= 31 &* width }
    }
}

@_cdecl("lookup")
public func lookup(_ nodes: UnsafePointer<UInt32>, _ n: Int, _ role: UInt32, _ name: UInt32) -> Int {
    var i = 0
    while i < n {
        if nodes[i] == role && nodes[i &+ 1] == name { return i / 2 }
        i &+= 2
    }
    return n / 2
}

@_cdecl("dispatch_one")
public func dispatchOne(_ s: OpaquePointer) -> Int32 {
    var gen: UInt64 = 0
    var next: UInt64 = 0
    var r = md_wait(s, 0, 0, &gen)
    if r != MD_OK.rawValue { return r }
    r = md_probe(s, "textbox", "Filter", "old")
    if r != MD_OK.rawValue { return r }
    r = md_send(s, gen, Int32(MD_SET.rawValue), "textbox", "Filter", "new", 0, 0, 0, 0)
    if r != MD_OK.rawValue { return r }
    if md_wait(s, gen, 0, &next) != MD_OK.rawValue || next <= gen { return MD_UNKNOWN.rawValue }
    if md_probe(s, "textbox", "Filter", "new") != MD_OK.rawValue { return MD_UNKNOWN.rawValue }
    return Int32(MD_OK.rawValue)
}
