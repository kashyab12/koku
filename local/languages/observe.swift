@_cdecl("swift_batch")
public func batch(_ session: OpaquePointer, _ after: UInt64, _ expected: Int32,
                  _ generation: UInt64, _ count: UInt64) -> UInt64 {
    for i in 0..<count {
        var gen: UInt64 = 0
        if md_wait(session, after, 0, &gen) != expected || gen != generation { return i }
    }
    return count
}
