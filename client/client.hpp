#pragma once
#include "../include/md_driver.h"
#include <bit>
#include <chrono>
#include <optional>
#include <span>
#include <stdexcept>
#include <string>
#include <vector>

namespace native_cu {
using Bytes = std::vector<uint8_t>;
using Text = std::optional<std::string>;
using Clock = std::chrono::steady_clock;

struct Condition {
    Text role, name, expected = {};
};
struct Step {
    uint64_t generation;
    md_op op;
    Condition before, after;
    Condition target = {};
    int32_t x = 0, y = 0, x2 = 0, y2 = 0;
};
struct Reply {
    uint32_t id;
    int32_t status, cause;
    uint32_t verified;
    uint64_t generation;
    uint32_t used, width, height;
    Bytes data;
};
struct Unknown : std::runtime_error {
    Unknown() : runtime_error("Incomplete or invalid exchange. Delivery unknown.") {}
};

namespace wire {
enum Command : uint32_t { Open = 1, Wait, Tree, Frame, Probe, Run, Close };
inline void require(bool ok) {
    if (!ok) throw std::invalid_argument("Invalid v1 request");
}
inline void word(Bytes& b, uint32_t n) {
    for (unsigned i = 0; i < 32; i += 8) b.push_back(uint8_t(n >> i));
}
inline void wide(Bytes& b, uint64_t n) {
    word(b, uint32_t(n));
    word(b, uint32_t(n >> 32));
}
inline void put(Bytes& b, const Text& s) {
    if (!s) return word(b, 0);
    require(s->size() < 1048576 && b.size() + 5 + s->size() <= 1048584 &&
            s->find('\0') == std::string::npos);
    word(b, uint32_t(s->size() + 1));
    b.insert(b.end(), s->begin(), s->end());
    b.push_back(0);
}
inline void put(Bytes& b, const Condition& c) {
    put(b, c.role);
    put(b, c.name);
    put(b, c.expected);
}
inline void put(Bytes& b, const Step& s) {
    require(s.generation && s.op >= MD_PRESS && s.op <= MD_MOVE);
    wide(b, s.generation);
    word(b, s.op);
    for (auto n : {s.x, s.y, s.x2, s.y2}) word(b, uint32_t(n));
    put(b, s.target);
    put(b, s.before);
    put(b, s.after);
}
inline uint32_t get(const uint8_t* p) {
    return p[0] | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24;
}
} // namespace wire

// One owner. Split wait/run so an event loop can cancel before draining a reply.
template<class Transport>
class Client {
    Transport& io;
    uint32_t id = 0, binding = 0, limit = 0;
    uint64_t latest = 0, after = 0;
    std::optional<wire::Command> pending;
    Clock::time_point deadline;
    bool terminal = false, cancelled = false;

    void ready() const {
        if (terminal || pending || id == UINT32_MAX) throw std::logic_error("Session unavailable");
    }
    template<class Encode>
    void start(wire::Command cmd, uint32_t ms, Encode encode, uint32_t bound = 0) {
        ready();
        wire::require((cmd == wire::Open) == !binding && ms <= 60000 && (ms || cmd == wire::Wait));
        Bytes b(4);
        wire::word(b, id + 1);
        wire::word(b, cmd);
        wire::word(b, ms);
        wire::word(b, binding);
        encode(b);
        wire::require(b.size() <= 1048584);
        for (int i = 0; i < 4; ++i) b[i] = uint8_t((b.size() - 8) >> (8*i));
        ++id;
        pending = cmd;
        limit = bound;
        cancelled = false;
        deadline = Clock::now() + std::chrono::milliseconds(ms + 2000);
        send(b);
    }
    void send(const Bytes& b) {
        try { io.write(b, deadline); }
        catch (...) { terminal = true; throw Unknown(); }
    }
    bool valid(const Reply& r) const {
        if (r.id != id || r.status < MD_TIMEOUT || r.status > MD_OK ||
            r.cause < MD_TIMEOUT || r.cause > 0 ||
            (r.cause && (pending != wire::Run || r.status != MD_UNKNOWN))) return false;
        if (pending == wire::Run) {
            if (r.verified > limit || (r.status == MD_OK) != (r.verified == limit)) return false;
        } else if (r.verified) return false;
        if (pending != wire::Frame && (r.width || r.height)) return false;
        if (pending != wire::Frame && pending != wire::Tree && r.used) return false;
        if (pending == wire::Close && r.status == MD_OK) return !r.generation;
        if (r.generation < latest || (binding && !r.generation)) return false;
        if (r.status != MD_OK) return true; // Size hints are never payload lengths here.
        if (!r.generation || (pending == wire::Wait && r.generation <= after)) return false;
        if (pending == wire::Tree) return r.used >= 2 && r.used <= limit;
        if (pending == wire::Frame)
            return r.used && r.used <= limit && !(r.used % 4) &&
                   uint64_t(r.width) * r.height == r.used / 4;
        return true;
    }
    enum class Foreground { Deny, Allow };
    Reply open(uint32_t pid, const Text& title, Foreground foreground) {
        start(wire::Open, 1000, [&](Bytes& b) {
            wire::word(b, pid);
            wire::word(b, foreground == Foreground::Allow ? MD_ALLOW_FOREGROUND : 0);
            wire::put(b, title);
        });
        return receive();
    }
public:
    explicit Client(Transport& transport) : io(transport) {}
    Client(const Client&) = delete;
    Client& operator=(const Client&) = delete;
    bool stopped() const { return terminal; }
    Reply bind(uint32_t pid, const Text& title) {
        return open(pid, title, Foreground::Deny);
    }
    Reply bindForeground(uint32_t pid, const Text& title) {
        return open(pid, title, Foreground::Allow);
    }
    Reply close() {
        start(wire::Close, 1000, [](Bytes&) {});
        return receive();
    }
    void begin_wait(uint64_t since = 0, uint32_t ms = 0) {
        start(wire::Wait, ms, [&](Bytes& b) { wire::wide(b, since); });
        after = since;
    }
    Reply tree(uint32_t cap) {
        wire::require(cap <= 4194304);
        start(wire::Tree, 1000, [&](Bytes& b) { wire::word(b, cap); }, cap);
        return receive();
    }
    Reply frame(uint32_t cap) {
        wire::require(cap <= 67108864);
        start(wire::Frame, 1000, [&](Bytes& b) { wire::word(b, cap); }, cap);
        return receive();
    }
    Reply probe(const Condition& c) {
        start(wire::Probe, 1000, [&](Bytes& b) { wire::put(b, c); });
        return receive();
    }
    void begin_run(std::span<const Step> steps, uint32_t ms = 1000) {
        wire::require(!steps.empty() && steps.size() <= 32);
        start(wire::Run, ms, [&](Bytes& b) {
            wire::word(b, uint32_t(steps.size()));
            for (const auto& s : steps) wire::put(b, s);
        }, uint32_t(steps.size()));
    }
    Reply run(std::span<const Step> steps, uint32_t ms = 1000) {
        begin_run(steps, ms);
        return receive();
    }
    void cancel() {
        if (terminal || !pending || cancelled) throw std::logic_error("No cancellable request");
        Bytes b(4);
        wire::word(b, id);
        cancelled = true;
        send(b);
    }
    Reply receive() {
        if (terminal || !pending) throw std::logic_error("No pending request");
        terminal = true; // Includes allocation failures after dispatch.
        try {
            uint8_t h[36];
            io.read(h, deadline);
            using wire::get;
            Reply r{get(h), std::bit_cast<int32_t>(get(h+4)), std::bit_cast<int32_t>(get(h+8)),
                    get(h+12), get(h+16) | uint64_t(get(h+20)) << 32,
                    get(h+24), get(h+28), get(h+32), {}};
            if (!valid(r)) throw Unknown();
            if (r.status == MD_OK) {
                if (pending == wire::Open) binding = id;
                if (pending == wire::Close) binding = 0;
                r.data.resize(r.used);
                if (r.used) io.read(r.data, deadline);
            }
            latest = r.generation;
            pending.reset();
            terminal = r.status == MD_UNKNOWN;
            return r;
        } catch (...) { throw Unknown(); }
    }
};
} // namespace native_cu
