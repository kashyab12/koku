#pragma once

#include "session_pool.hpp"
#include <algorithm>
#include <atomic>

namespace native_cu::workflow {

// SessionPool performs synchronous I/O on the calling thread. Cap even
// PROBE and the client's normal reply grace at the invocation deadline.
namespace detail {
struct Deadline {
    static inline thread_local Clock::time_point end = Clock::time_point::max();
    Clock::time_point previous = end;
    explicit Deadline(uint32_t ms) {
        end = std::min(previous, Clock::now() + std::chrono::milliseconds(ms));
    }
    ~Deadline() { end = previous; }
    static Clock::time_point clamp(Clock::time_point limit) {
        if (Clock::now() >= end) throw Unknown();
        return std::min(end, limit);
    }
};
}

template<class IO>
struct Bounded {
    IO io;
    template<class... Args>
    explicit Bounded(Args&&... args) : io(std::forward<Args>(args)...) {}
    void read(std::span<uint8_t> b, Clock::time_point end) {
        io.read(b, detail::Deadline::clamp(end));
    }
    void write(const Bytes& b, Clock::time_point end) {
        io.write(b, detail::Deadline::clamp(end));
    }
};

// Host code supplies all alternatives, including every generation. An
// observation can select a batch, never grant a new action or rewrite it.
using Batch = std::span<const Step>;
struct Stage {
    Condition probe;
    std::span<const Batch> alternatives;
};
struct Limits { uint32_t actions, ms; };
struct Receipt {
    int32_t status = MD_REFUSED, cause = 0;
    uint32_t verified = 0, completed = 0;
    uint64_t generation = 0;
};

namespace detail {
inline bool field(const Text& s) {
    return !s || (s->size() <= 2048 && s->find('\0') == std::string::npos);
}
inline bool named(const Condition& c) {
    return c.role && !c.role->empty() && c.name && !c.name->empty() &&
           field(c.role) && field(c.name) && field(c.expected);
}
inline bool allowed(std::span<const Stage> stages, Limits limits) {
    if (!limits.ms || limits.ms > 60000 || !limits.actions || limits.actions > 32 ||
        stages.empty() || stages.size() > 8) return false;
    size_t total = 0;
    for (const auto& stage : stages) {
        auto choices = stage.alternatives;
        if (!named(stage.probe) || choices.empty() || choices.size() > 4) return false;
        size_t longest = 0;
        for (size_t i = 0; i < choices.size(); ++i) {
            auto steps = choices[i];
            if (steps.empty() || steps.size() > 32) return false;
            longest = std::max(longest, steps.size());
            for (size_t j = 0; j < i; ++j)
                if (choices[j].front().generation == steps.front().generation) return false;
            for (const auto& s : steps) {
                if (!s.generation || !named(s.target) || !named(s.before) || !named(s.after) ||
                    s.x || s.y || s.x2 || s.y2) return false;
                if (s.op == MD_PRESS && s.target.role == "button" && !s.target.expected) continue;
                if (s.op == MD_SET && s.target.role == "textbox" && s.target.expected) continue;
                return false;
            }
        }
        total += longest;
    }
    return total <= limits.actions;
}
}

// Host-only, serialized for the entire invocation on an already bound
// lane. The dispatcher authenticates the caller and looks up their program.
template<class IO, size_t N>
Receipt run(SessionPool<Bounded<IO>, N>& pool, uint64_t agent,
            const typename SessionPool<Bounded<IO>, N>::Handle& handle,
            std::span<const Stage> stages, Limits limits, const std::atomic_bool& stop) {
    Receipt out;
    detail::Deadline budget(limits.ms);
    if (!detail::allowed(stages, limits)) return out;
    auto halted = [&] {
        if (stop.load()) out.status = MD_CANCELLED;
        else if (Clock::now() >= budget.end) out.status = MD_TIMEOUT;
        else return false;
        return true;
    };
    auto record = [&](const Reply& r) {
        out.status = r.status;
        out.cause = r.cause;
        out.generation = r.generation;
        out.verified += r.verified;
        return r.status == MD_OK;
    };
    bool pending = false;
    try {
        for (const auto& stage : stages) {
            if (halted() || !record(pool.probe(agent, handle, stage.probe)) || halted()) return out;
            Batch selected;
            for (auto batch : stage.alternatives)
                if (batch.front().generation == out.generation) selected = batch;
            if (selected.empty()) {
                out.status = MD_STALE;
                return out;
            }
            auto plan = pool.plan(agent, handle, selected);
            if (halted()) return out;
            auto left = std::chrono::duration_cast<std::chrono::milliseconds>(
                budget.end - Clock::now()).count();
            if (left <= 0) {
                out.status = MD_TIMEOUT;
                return out;
            }
            pool.begin(agent, handle, plan, uint32_t(left));
            pending = true;
            if (stop.load()) pool.cancel(agent, handle);
            auto reply = pool.receive(agent, handle);
            pending = false;
            if (!record(reply)) return out;
            ++out.completed;
            if (halted()) return out;
        }
    } catch (const std::logic_error&) {
        out.status = pending ? MD_UNKNOWN : MD_REFUSED;
    } catch (...) {
        out.status = MD_UNKNOWN;
    }
    return out;
}
} // namespace native_cu::workflow
