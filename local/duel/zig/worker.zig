// The C runtime owns startup. The bridge owns the reader thread, strings,
// output storage and adapter calls. This thread owns all execution policy.
const std = @import("std");

extern fn mw_start() i32;
extern fn mw_next() u32;
extern fn mw_word() u32;
extern fn mw_long() u64;
extern fn mw_string(slot: u32) i32;
extern fn mw_complete() i32;
extern fn mw_elapsed() i32;
extern fn mw_reply(status: i32, cause: i32, generation: u64, verified: u32) void;
extern fn mw_open(pid: u32, flags: u32) i32;
extern fn mw_close() void;
extern fn mw_wait(after: u64, timeout: u32) i32;
extern fn mw_generation() u64;
extern fn mw_probe(slot: u32) i32;
extern fn mw_send(gen: u64, op: u32, slot: u32, x: u32, y: u32, dx: u32, dy: u32) i32;
extern fn mw_read(frame: u32, capacity: u32) i32;

// Keep checked builds linkable with the platform C linker. A broken
// invariant must terminate the worker without fabricating a reply.
pub const panic = std.debug.FullPanic(fail);
fn fail(_: []const u8, _: ?usize) noreturn {
    @trap();
}

const ok = 1;
const unmet = 0;
const refused = -1;
const unknown = -2;
const stale = -3;
const unsupported = -4;
const cancelled = -5;
const timeout = -6;

const Receipt = struct {
    cause: i32 = 0,
    verified: u32 = 0,
};

const Budget = struct {
    limit: i32,

    fn remaining(self: Budget) i32 {
        const elapsed = mw_elapsed();
        if (elapsed < 0) return cancelled;
        if (self.limit == 0) return 0; // Only WAIT can poll with no budget.
        if (elapsed >= self.limit) return timeout;
        return self.limit - elapsed;
    }

    fn checked(self: Budget, result: i32) i32 {
        const left = self.remaining();
        if (left < 0) return left;
        if (result < timeout or result > ok) return unknown;
        return result;
    }
};

fn condition(slot: u32) bool {
    const role = mw_string(slot);
    const name = mw_string(slot + 1);
    _ = mw_string(slot + 2);
    return role > 0 and name >= 0;
}

const Step = struct {
    generation: u64,
    op: u32,
    slot: u32,
    x: u32,
    y: u32,
    dx: u32,
    dy: u32,

    fn decode(slot: u32) ?Step {
        const generation = mw_long();
        const op = mw_word();
        const x = mw_word();
        const y = mw_word();
        const dx = mw_word();
        const dy = mw_word();
        const role = mw_string(slot);
        const name = mw_string(slot + 1);
        const value = mw_string(slot + 2);
        if (!condition(slot + 3) or !condition(slot + 6) or generation == 0) return null;

        const point = x <= std.math.maxInt(i32) and y <= std.math.maxInt(i32);
        const end = dx <= std.math.maxInt(i32) and dy <= std.math.maxInt(i32);
        const origin = x == 0 and y == 0;
        const zero = dx == 0 and dy == 0;
        const unnamed = role < 0 and name < 0;
        const valid = switch (op) {
            1 => origin and zero and role > 0 and name >= 0 and value < 0,
            2 => origin and zero and role > 0 and name >= 0 and value >= 0,
            3, 8 => point and zero and unnamed and value < 0,
            4 => point and end and unnamed and value < 0,
            5 => point and !zero and unnamed and value < 0, // Signed scroll deltas.
            6, 7 => origin and zero and unnamed and value > 0,
            else => false,
        };
        if (!valid) return null;
        return .{ .generation = generation, .op = op, .slot = slot, .x = x, .y = y, .dx = dx, .dy = dy };
    }
};

const Binding = struct {
    id: u32 = 0,
    latest: u64 = 0,
    blocked: bool = false,

    fn observe(self: *Binding, after: u64, budget: Budget) i32 {
        const left = budget.remaining();
        if (left < 0) return left;
        const result = budget.checked(mw_wait(after, if (after == 0) 0 else @intCast(left)));
        if (result != ok) return result;
        const generation = mw_generation();
        if (generation <= after or generation < self.latest) {
            self.blocked = true;
            return unknown;
        }
        self.latest = generation;
        return ok;
    }

    fn verify(self: *Binding, slot: u32, budget: Budget) i32 {
        const first = self.observe(0, budget);
        if (first != ok) return first;
        while (true) {
            const before = self.latest;
            const post = budget.checked(mw_probe(slot));
            if (post < 0) return post;
            // A match must survive an immediate generation check. On a
            // miss, wait for change since the sample before the probe.
            const result = self.observe(if (post == ok) 0 else before, budget);
            if (result != ok) return result;
            if (post == ok and self.latest == before) return ok;
        }
    }

    fn run(self: *Binding, receipt: *Receipt, budget: Budget) i32 {
        var storage: [32]Step = undefined;
        const count = mw_word();
        if (count == 0 or count > storage.len) return refused;
        const steps = storage[0..count];
        for (steps, 0..) |*step, i| {
            step.* = Step.decode(@intCast(i * 9)) orelse return refused;
        }
        if (mw_complete() != 1 or self.blocked) return refused;

        for (steps) |s| {
            if (self.latest != s.generation) return stale;
            const current = self.observe(0, budget);
            if (current != ok) return current;
            if (self.latest != s.generation) return stale;
            const pre = budget.checked(mw_probe(s.slot + 3));
            if (pre != ok) return pre;
            const post = budget.checked(mw_probe(s.slot + 6));
            if (post == ok) return refused;
            if (post != unmet) return post;
            const left = budget.remaining();
            if (left < 0) return left;

            const sent = mw_send(s.generation, s.op, s.slot, s.x, s.y, s.dx, s.dy);
            const result = switch (sent) {
                refused, stale, unsupported => return sent,
                ok => self.verify(s.slot + 6, budget),
                else => sent,
            };
            if (result != ok) {
                // Input may have landed. Never retry on this binding.
                self.blocked = true;
                receipt.cause = result;
                return unknown;
            }
            receipt.verified += 1;
        }
        return ok;
    }

    fn open(self: *Binding, id: u32, budget: Budget) i32 {
        const pid = mw_word();
        const flags = mw_word();
        if (self.id != 0 or pid == 0 or pid > std.math.maxInt(i32) or flags > 1) return refused;
        if (mw_string(0) <= 0 or mw_complete() != 1) return refused;
        const left = budget.remaining();
        if (left < 0) return left;
        const opened = budget.checked(mw_open(pid, flags));
        const result = if (opened == ok) self.observe(0, budget) else opened;
        if (result == ok) self.id = id else mw_close();
        return result;
    }

    fn read(self: *Binding, command: u32, budget: Budget) i32 {
        var capacity: u32 = 0;
        if (command == 5) {
            if (!condition(0)) return refused;
        } else {
            capacity = mw_word();
            if (capacity > 67108864 or (command == 3 and capacity > 4194304)) return refused;
        }
        if (mw_complete() != 1) return refused;
        const before = self.observe(0, budget);
        if (before != ok) return before;
        const generation = self.latest;
        const result = budget.checked(if (command == 5) mw_probe(0) else mw_read(command - 3, capacity));
        if (result < 0) return result;
        const after = self.observe(0, budget);
        if (after != ok) return after;
        if (generation != self.latest) return stale;
        return result;
    }

    fn execute(self: *Binding, id: u32, receipt: *Receipt) i32 {
        const command = mw_word();
        const limit = mw_word();
        const binding = mw_word();
        if (binding != self.id or limit > 60000 or (limit == 0 and command != 2)) return refused;
        const budget = Budget{ .limit = @intCast(limit) };
        if (command == 1) return self.open(id, budget);
        if (self.id == 0) return refused;
        switch (command) {
            2 => {
                const after = mw_long();
                if (mw_complete() != 1) return refused;
                return self.observe(after, budget);
            },
            3...5 => return self.read(command, budget),
            6 => return self.run(receipt, budget),
            7 => {
                if (mw_complete() != 1) return refused;
                mw_close();
                self.* = .{};
                return ok;
            },
            else => return refused,
        }
    }
};

pub export fn main() c_int {
    if (mw_start() != 1) return 0;
    defer mw_close();
    var binding: Binding = .{};
    var high: u32 = 0;
    while (true) {
        const id = mw_next();
        if (id == 0) return 0;
        var receipt: Receipt = .{};
        var status: i32 = refused;
        if (id > high) {
            high = id;
            status = binding.execute(id, &receipt);
        }
        mw_reply(status, receipt.cause, binding.latest, receipt.verified);
    }
}
