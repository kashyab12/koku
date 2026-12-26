extern fn mw_start() i32;
extern fn mw_next() u32;
extern fn mw_word() u32;
extern fn mw_string(u32) i32;
extern fn mw_complete() i32;
extern fn mw_open(u32, u32) i32;
extern fn mw_wait(u64, u32) i32;
extern fn mw_generation() u64;
extern fn mw_read(u32, u32) i32;
extern fn mw_reply(i32, i32, u64, u32) void;
extern fn mw_close() void;

pub fn main() u8 {
    if (mw_start() != 1) return 1;
    defer mw_close();
    var binding: u32 = 0;
    var high: u32 = 0;
    var gen: u64 = 0;
    while (true) {
        const id = mw_next();
        if (id == 0) break;
        const op = mw_word();
        const budget = mw_word();
        const target = mw_word();
        var status: i32 = -1;
        if (id > high and budget == 5000 and target == binding) {
            if (op == 1 and binding == 0) {
                const pid = mw_word();
                const flags = mw_word();
                if (pid == 42 and flags == 0 and mw_string(0) > 0 and mw_complete() == 1 and
                    mw_open(pid, flags) == 1 and mw_wait(0, 0) == 1)
                {
                    gen = mw_generation();
                    binding = id;
                    status = 1;
                }
            } else if (op == 3 and binding != 0 and mw_word() == 4096 and mw_complete() == 1 and
                mw_wait(0, 0) == 1 and mw_generation() == gen and
                mw_read(0, 4096) == 1 and mw_wait(0, 0) == 1 and mw_generation() == gen)
            {
                status = 1;
            }
        }
        high = @max(high, id);
        mw_reply(status, 0, gen, 0);
    }
    return 0;
}
