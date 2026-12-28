#pragma once
#include "session.hpp"
#include <array>
#include <mutex>

namespace native_cu {

// One trusted dispatcher per set of shared desktops. No worker threads,
// blocking I/O or transport destruction under the admission lock.
template<class Transport, size_t Capacity>
class SessionPool {
    static_assert(Capacity > 0);
    struct Token { bool background; };
    using Identity = std::shared_ptr<const Token>;
    using SessionType = Session<Transport>;

public:
    struct Owner {
        uint64_t agent, desktop, stream;
    };
    class Handle {
        friend class SessionPool;
        Identity token;
        size_t slot;
        Handle(Identity id, size_t index) : token(std::move(id)), slot(index) {}
    };
    using Plan = typename SessionType::Plan;
    struct Retired {
        std::unique_ptr<Transport> transport;
        bool uncertain;
    };
    struct Busy : std::logic_error {
        Busy() : logic_error("Lane or desktop reserved") {}
    };

private:
    struct Lane {
        Owner owner{};
        Identity token;
        std::unique_ptr<Transport> transport;
        std::optional<SessionType> session;
        bool busy = false, revoked = false, pending = false;
        bool uncertain = false, dirty = false;
    };
    std::array<Lane, Capacity> lanes;
    std::mutex mutex;

    Lane& lookup(const Handle& h) {
        auto& l = lanes[h.slot];
        if (!h.token || l.token != h.token) throw std::logic_error("Expired handle");
        return l;
    }

    enum class Op { bind, probe, plan, begin, cancel, receive, close };

    // Keep the slot pinned while the session is used without the mutex.
    class Call {
        SessionPool& pool;
        Lane* lane;
        Op op;
        bool completed = false, unknown = false;
    public:
        Call(SessionPool& p, uint64_t agent, const Handle& h, Op operation)
            : pool(p), op(operation) {
            std::lock_guard lock(pool.mutex);
            lane = &pool.lookup(h);
            if (!agent || lane->owner.agent != agent || lane->revoked)
                throw std::logic_error("Unauthorized lane");
            if (lane->busy) throw Busy();
            if (lane->pending != (op == Op::cancel || op == Op::receive))
                throw std::logic_error("Unexpected pending state");
            if (op == Op::begin || op == Op::plan) {
                if (lane->dirty) throw std::logic_error("Fresh probe required");
            }
            if (op != Op::close && !lane->pending) {
                for (auto& peer : pool.lanes)
                    if (peer.token && peer.owner.desktop == lane->owner.desktop &&
                        (peer.busy || peer.pending || peer.uncertain)) throw Busy();
            }
            lane->busy = true;
        }
        Call(const Call&) = delete;
        SessionType& session() { return *lane->session; }
        void success() { completed = true; }
        Reply result(Reply r) {
            unknown = r.status == MD_UNKNOWN;
            completed = true;
            return r;
        }
        void lost() { unknown = true; }
        ~Call() {
            std::lock_guard lock(pool.mutex);
            lane->busy = false;
            if (unknown) lane->uncertain = lane->revoked = true;
            if (op == Op::begin && (completed || unknown)) {
                lane->pending = true;
                // Same generation does not make a peer's observations fresh.
                for (auto& peer : pool.lanes)
                    if (&peer != lane && peer.token && peer.owner.desktop == lane->owner.desktop)
                        peer.dirty = true;
            }
            if (completed && op == Op::receive) lane->pending = false;
            if (completed && (op == Op::bind || op == Op::probe)) lane->dirty = false;
        }
    };

    template<class F>
    Reply exchange(uint64_t agent, const Handle& h, Op op, F f) {
        Call call(*this, agent, h, op);
        try { return call.result(f(call.session())); }
        catch (const std::logic_error&) { throw; } // Session preflight, no dispatch
        catch (...) { call.lost(); throw; }
    }

    // Host only. Transfer a fresh stream after admission. Rejections leave
    // the caller's unique_ptr intact, even on session allocation failure.
    Handle reserve(Owner owner, std::unique_ptr<Transport>&& io, bool background) {
        if (!owner.agent || !owner.desktop || !owner.stream || !io)
            throw std::invalid_argument("Missing owner or stream");
        std::lock_guard lock(mutex);
        size_t index = Capacity;
        for (size_t i = 0; i < Capacity; ++i) {
            auto& l = lanes[i];
            if (!l.token) index = i;
            else if (l.owner.stream == owner.stream) throw Busy();
        }
        if (index == Capacity) throw Busy();
        auto token = std::make_shared<Token>(Token{background});
        auto& l = lanes[index];
        l.session.emplace(*io);
        l.transport = std::move(io);
        l.owner = owner;
        l.token = token;
        return Handle(std::move(token), index);
    }

public:
    Handle admit(Owner owner, std::unique_ptr<Transport>&& io) {
        return reserve(owner, std::move(io), false);
    }

    // The host attests isolation of this worker and its targets for the
    // full lane lifetime. A desktop ID alone proves nothing about isolation.
    enum class Isolation { unknown, shared, host_isolated };
    Handle admit_background(Owner owner, std::unique_ptr<Transport>&& io, Isolation isolation) {
        if (isolation != Isolation::host_isolated)
            throw std::invalid_argument("Background use requires an isolated backend");
        return reserve(owner, std::move(io), true);
    }

    Reply bind(uint64_t agent, const Handle& h, uint32_t pid, const Text& title) {
        return exchange(agent, h, Op::bind, [&](auto& s){ return s.bind(pid, title); });
    }
    Reply probe(uint64_t agent, const Handle& h, const Condition& condition) {
        return exchange(agent, h, Op::probe, [&](auto& s){ return s.probe(condition); });
    }
    Plan plan(uint64_t agent, const Handle& h, std::span<const Step> steps) {
        Call call(*this, agent, h, Op::plan);
        // Session copies the steps and rejects foreign plans at begin.
        if (h.token->background) {
            if (steps.size() > 32) throw std::invalid_argument("Too many steps");
            for (const auto& s : steps) {
                if (!s.target.name || s.x || s.y || s.x2 || s.y2)
                    throw std::invalid_argument("Expected a named background target without coordinates");
                if (s.op == MD_PRESS && s.target.role == "button" && !s.target.expected) continue;
                if (s.op == MD_SET && s.target.role == "textbox" && s.target.expected) continue;
                throw std::invalid_argument("Unsupported background action");
            }
        }
        return call.session().plan(steps);
    }
    void begin(uint64_t agent, const Handle& h, const Plan& plan, uint32_t ms = 1000) {
        Call call(*this, agent, h, Op::begin);
        try { call.session().begin(plan, ms); call.success(); }
        catch (const std::logic_error&) { throw; }
        catch (...) { call.lost(); throw; }
    }
    void cancel(uint64_t agent, const Handle& h) {
        Call call(*this, agent, h, Op::cancel);
        try { call.session().cancel(); }
        catch (const std::logic_error&) { throw; }
        catch (...) { call.lost(); throw; }
    }
    Reply receive(uint64_t agent, const Handle& h) {
        return exchange(agent, h, Op::receive, [](auto& s){ return s.receive(); });
    }
    Reply close(uint64_t agent, const Handle& h) {
        return exchange(agent, h, Op::close, [](auto& s){ return s.close(); });
    }

    // Host only. Already admitted calls retain their slot until they return.
    void revoke(const Handle& h) {
        std::lock_guard lock(mutex);
        lookup(h).revoked = true;
    }
    Retired detach(const Handle& h) {
        std::lock_guard lock(mutex);
        auto& l = lookup(h);
        l.revoked = true;
        if (l.busy) throw Busy();
        if (!l.transport) throw std::logic_error("Already detached");
        l.uncertain |= l.pending;
        l.session.reset();
        return {std::move(l.transport), l.uncertain};
    }
    // Host attests the worker is gone and any uncertainty reconciled.
    void release_after_cleanup(const Handle& h) {
        std::lock_guard lock(mutex);
        auto& l = lookup(h);
        if (l.transport) throw std::logic_error("Detach before release");
        l.token.reset();
        l.owner = {};
        l.revoked = l.pending = l.uncertain = l.dirty = false;
    }
};
} // namespace native_cu
