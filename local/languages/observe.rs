use std::ffi::c_void;

extern "C" {
    fn md_wait(s: *mut c_void, after: u64, timeout_ms: u32, generation: *mut u64) -> i32;
}

// Safety: the runner keeps the session alive and exclusively borrowed for the batch.
#[no_mangle]
pub unsafe extern "C" fn rust_batch(
    s: *mut c_void, after: u64, expected: i32, generation: u64, count: u64,
) -> u64 {
    for i in 0..count {
        let mut gen = 0;
        if md_wait(s, after, 0, &mut gen) != expected || gen != generation {
            return i;
        }
    }
    count
}
