extern "C" {
    fn mw_start() -> i32;
    fn mw_next() -> u32;
    fn mw_word() -> u32;
    fn mw_string(slot: u32) -> i32;
    fn mw_complete() -> i32;
    fn mw_open(pid: u32, flags: u32) -> i32;
    fn mw_wait(after: u64, timeout: u32) -> i32;
    fn mw_generation() -> u64;
    fn mw_read(frame: u32, cap: u32) -> i32;
    fn mw_reply(status: i32, cause: i32, gen: u64, verified: u32);
    fn mw_close();
}

fn main() {
    // The bridge has one owner. Only read from an open session with a complete request.
    unsafe {
        if mw_start() != 1 {
            std::process::exit(1)
        }
        let (mut binding, mut high, mut gen) = (0, 0, 0);
        loop {
            let id = mw_next();
            if id == 0 {
                break;
            }
            let (op, budget, target) = (mw_word(), mw_word(), mw_word());
            let mut status = -1;
            if id > high && budget == 5000 && target == binding {
                if op == 1 && binding == 0 {
                    let (pid, flags) = (mw_word(), mw_word());
                    if pid == 42
                        && flags == 0
                        && mw_string(0) > 0
                        && mw_complete() == 1
                        && mw_open(pid, flags) == 1
                        && mw_wait(0, 0) == 1
                    {
                        gen = mw_generation();
                        binding = id;
                        status = 1;
                    }
                } else if op == 3
                    && binding != 0
                    && mw_word() == 4096
                    && mw_complete() == 1
                    && mw_wait(0, 0) == 1
                    && mw_generation() == gen
                    && mw_read(0, 4096) == 1
                    && mw_wait(0, 0) == 1
                    && mw_generation() == gen
                {
                    status = 1;
                }
            }
            high = high.max(id);
            mw_reply(status, 0, gen, 0);
        }
        mw_close();
    }
}
