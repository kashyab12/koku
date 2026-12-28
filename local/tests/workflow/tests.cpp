#include "workflow.hpp"
#include <iostream>
#include <source_location>

using namespace native_cu;
using namespace native_cu::workflow;
constexpr uint64_t G = (1ULL << 53) + 1;

static void check(bool ok, std::source_location at = std::source_location::current()) {
    if (!ok) throw std::runtime_error("Failed line " + std::to_string(at.line()));
}

struct Script {
    std::atomic_bool stop{false};
    bool cancel = false, lose = false;
    unsigned writes = 0, cancels = 0, reads = 0, runs = 0;
    uint32_t command = 0, count = 0;
    uint64_t generation = G;
    int32_t probe = MD_OK, result = MD_OK;
    Clock::time_point latest = Clock::time_point::max();
    void write(const Bytes& b, Clock::time_point end) {
        check(end <= latest);
        if (b.size() == 8) {
            check(wire::get(&b[4]) == writes && command == wire::Run);
            ++cancels;
            return;
        }
        command = wire::get(&b[8]);
        ++writes;
        if (command == wire::Run) {
            ++runs;
            count = wire::get(&b[20]);
            if (cancel) stop = true;
        }
    }
    void read(std::span<uint8_t> out, Clock::time_point end) {
        check(end <= latest);
        ++reads;
        if (command == wire::Run && lose) throw Unknown();
        int32_t status = command == wire::Run ? result : command == wire::Probe ? probe : MD_OK;
        uint32_t verified = command == wire::Run ? (status == MD_OK ? count : 1) : 0;
        generation += verified;
        Bytes b;
        wire::word(b, reads);
        wire::word(b, status);
        wire::word(b, status == MD_UNKNOWN ? MD_TIMEOUT : 0);
        wire::word(b, verified);
        wire::wide(b, generation);
        b.resize(36);
        std::copy(b.begin(), b.end(), out.begin());
    }
};

struct Fixture {
    SessionPool<Bounded<Script>, 1> pool;
    std::unique_ptr<Bounded<Script>> transport = std::make_unique<Bounded<Script>>();
    Script& io = transport->io;
    decltype(pool)::Handle h = pool.admit({7, 1, 1}, std::move(transport));
    Condition ready{"label", "State", "Ready"};
    Step press{G, MD_PRESS, ready, {"label", "State", "Sent"}, {"button", "Submit"}};
    std::array<Step, 2> steps{press, press};
    std::array<Batch, 1> batches{steps};
    std::array<Stage, 2> stages{Stage{ready, batches}, Stage{ready, batches}};
    Fixture() {
        steps[1].generation++;
        check(pool.bind(7, h, 42, "Fixture").status == MD_OK);
        io.latest = Clock::now() + std::chrono::milliseconds(500);
    }
    Receipt execute(uint64_t agent = 7, Limits limits = {4, 200}) {
        return run(pool, agent, h, stages, limits, io.stop);
    }
};

int main() {
    {
        Fixture f;
        check(f.execute(8).status == MD_REFUSED);
        for (auto l : {Limits{3, 200}, Limits{33, 200}, Limits{4, 0}, Limits{4, 60001}})
            check(f.execute(7, l).status == MD_REFUSED);
        f.steps[1].op = MD_KEY;
        check(f.execute().status == MD_REFUSED);
        f.steps[1].op = MD_PRESS;
        f.steps[1].target.name = std::string(2049, 'x');
        check(f.execute().status == MD_REFUSED);
        f.steps[1].target.name = "Submit";
        std::array duplicate{f.batches[0], f.batches[0]};
        f.stages[1].alternatives = duplicate;
        check(f.execute().status == MD_REFUSED && f.io.writes == 1);
        f.stages[1].alternatives = f.batches;
        f.io.stop = true;
        check(f.execute().status == MD_CANCELLED && f.io.writes == 1);
    }
    {
        Fixture f;
        f.io.probe = MD_UNMET;
        check(f.execute().status == MD_UNMET && f.io.runs == 0);
    }
    {
        Fixture f;
        auto r = f.execute();
        check(r.status == MD_STALE && r.completed == 1 && r.verified == 2 && f.io.runs == 1);
    }
    for (auto status : {MD_STALE, MD_UNKNOWN}) {
        Fixture f;
        f.io.result = status;
        auto r = f.execute();
        check(r.status == status && r.verified == 1 && r.completed == 0 && f.io.runs == 1);
        check(r.cause == (status == MD_UNKNOWN ? MD_TIMEOUT : 0));
        check(f.pool.detach(f.h).uncertain == (status == MD_UNKNOWN));
    }
    for (bool lose : {false, true}) {
        Fixture f;
        f.io.cancel = true;
        f.io.lose = lose;
        auto r = f.execute();
        check(r.status == (lose ? MD_UNKNOWN : MD_CANCELLED) && r.verified == (lose ? 0u : 2u));
        check(f.io.cancels == 1 && f.io.runs == 1 && f.io.reads == 3);
        check(f.pool.detach(f.h).uncertain == lose);
    }
    std::cout << "PASS policy, deadlines, stale, uncertainty, cancellation and drain\n";
}
