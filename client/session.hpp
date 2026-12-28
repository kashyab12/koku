#pragma once

#include "client.hpp"
#include <memory>
#include <utility>

namespace native_cu {

// One serialized owner, one exclusive transport, one bind. No implicit I/O
// on destruction. The caller owns the pipes and the worker's lifetime.
template<class Transport>
class Session {
    struct Identity {};
    const std::shared_ptr<const Identity> identity = std::make_shared<Identity>();
    Client<Transport> client;
    enum class State { fresh, ready, running, cancelling, close_only, ended };
    State state = State::fresh;
    uint32_t receipt = 0;
    uint64_t generation = 0;

    void expect(State required) const {
        if (client.stopped() || state != required)
            throw std::logic_error("Session unavailable for this operation");
    }

    Reply record(Reply r) {
        if (r.status == MD_OK && state != State::cancelling) {
            receipt = r.id;
            generation = r.generation;
            state = State::ready;
        } else {
            state = State::close_only;
        }
        return r;
    }

public:
    // Retaining identity prevents address reuse even if a plan outlives its
    // session. Receipt ids never wrap within a Client.
    class Plan {
        friend class Session;
        const std::shared_ptr<const Identity> owner;
        const uint32_t basis;
        const std::vector<Step> steps;
        Plan(const Session& s, std::span<const Step> input)
            : owner(s.identity), basis(s.receipt), steps(input.begin(), input.end()) {}
    };

    explicit Session(Transport& io) : client(io) {}

    Reply bind(uint32_t pid, const Text& title) {
        expect(State::fresh);
        auto r = client.bind(pid, title);
        if (r.status != MD_OK) {
            state = State::ended;
            return r;
        }
        return record(std::move(r));
    }

    Reply probe(const Condition& condition) {
        expect(State::ready);
        return record(client.probe(condition));
    }

    Plan plan(std::span<const Step> steps) const {
        expect(State::ready);
        if (steps.empty() || steps.size() > 32 || steps.front().generation != generation)
            throw std::invalid_argument("Expected 1-32 steps starting at the current generation");
        return Plan(*this, steps);
    }

    void begin(const Plan& p, uint32_t ms = 1000) {
        expect(State::ready);
        if (p.owner != identity || p.basis != receipt)
            throw std::invalid_argument("Foreign or superseded plan");
        client.begin_run(p.steps, ms);
        state = State::running;
    }

    void cancel() {
        expect(State::running);
        client.cancel();
        state = State::cancelling;
    }

    Reply receive() {
        return record(client.receive());
    }

    Reply run(const Plan& p, uint32_t ms = 1000) {
        begin(p, ms);
        return receive();
    }

    bool can_close() const {
        return !client.stopped() && (state == State::ready || state == State::close_only);
    }

    Reply close() {
        if (!can_close()) throw std::logic_error("Cannot close this session");
        state = State::ended;
        return client.close();
    }
};
} // namespace native_cu
