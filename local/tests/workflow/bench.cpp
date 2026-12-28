#include "workflow.hpp"
#include "pipes.hpp"
#include <iostream>
#include <sys/wait.h>

using namespace native_cu;
using namespace native_cu::workflow;
constexpr uint64_t G = (1ULL << 53) + 1;
static void check(bool ok) {
    if (!ok) throw std::runtime_error("Benchmark invariant failed");
}

struct Meter {
    Pipes pipes;
    unsigned calls = 0, sent = 0, received = 0;
    Meter(int rd, int wr) : pipes(rd, wr) {}
    void write(const Bytes& b, Clock::time_point end) {
        pipes.write(b, end);
        ++calls;
        sent += b.size();
    }
    void read(std::span<uint8_t> b, Clock::time_point end) {
        pipes.read(b, end);
        received += b.size();
    }
};

struct Worker {
    int in[2], out[2];
    pid_t child;
    using Pool = SessionPool<Bounded<Meter>, 1>;
    Pool pool;
    Meter* meter = nullptr;
    Pool::Handle start(const std::string& dir) {
        check(pipe(in) == 0 && pipe(out) == 0);
        for (int fd : {in[0], in[1], out[0], out[1]})
            check(fd > 2 && fcntl(fd, F_SETFD, FD_CLOEXEC) == 0);
        auto exe = dir + "/worker", adapter = "MD_ADAPTER=" + dir + "/md_fake.so";
        char* args[]{exe.data(), nullptr};
        char* env[]{adapter.data(), nullptr};
        child = fork();
        check(child >= 0);
        if (!child) {
            if (dup2(in[0], 0) < 0 || dup2(out[1], 1) < 0) _exit(2);
            execve(args[0], args, env);
            _exit(2);
        }
        close(in[0]);
        close(out[1]);
        auto io = std::make_unique<Bounded<Meter>>(out[0], in[1]);
        meter = &io->io;
        return pool.admit({7, 1, 1}, std::move(io));
    }
    Pool::Handle h;
    explicit Worker(const std::string& dir) : h(start(dir)) {
        check(pool.bind(7, h, 42, "Fixture").generation == G);
    }
    ~Worker() {
        close(in[1]);
        int status;
        pid_t result;
        do { result = waitpid(child, &status, 0); } while (result < 0 && errno == EINTR);
        close(out[0]);
        if (result != child || !WIFEXITED(status) || WEXITSTATUS(status)) std::abort();
    }
};

static Condition count(unsigned n) { return {"label", "count", std::to_string(n)}; }
static Step action(unsigned n) {
    return {G + n, MD_PRESS, count(n), count(n + 1), {"button", "Go"}};
}
static void dispatch(Worker& w, Batch b) {
    auto p = w.pool.plan(7, w.h, b);
    w.pool.begin(7, w.h, p);
    auto r = w.pool.receive(7, w.h);
    check(r.status == MD_OK && r.verified == b.size() && r.generation == b.back().generation + 1);
}

static void trial(Worker& w, unsigned mode, unsigned id, unsigned base, unsigned n) {
    // Alternate between a fresh form and one with the first step already complete.
    unsigned skip = id % 2;
    std::vector<Step> steps;
    for (unsigned i = 0; i < n; ++i) steps.push_back(action(base + i));
    if (skip) dispatch(w, Batch(steps).first(1));
    auto first = Batch(steps).first(n / 2);
    std::array choices{first, first.subspan(1)};
    std::array<Batch, 1> finish{Batch(steps).subspan(n / 2)};
    std::array stages{Stage{{"label", "count"}, choices}, Stage{count(base + n / 2), finish}};
    std::atomic_bool stop{false};
    auto& m = *w.meter;
    m.calls = m.sent = m.received = 0;
    auto start = Clock::now();
    if (mode == 2) {
        auto r = run(w.pool, 7, w.h, stages, {n, 1000}, stop);
        check(r.status == MD_OK && r.completed == 2 && r.verified == n - skip &&
              r.generation == G + base + n);
    } else {
        for (const auto& stage : stages) {
            auto r = w.pool.probe(7, w.h, stage.probe);
            check(r.status == MD_OK);
            Batch selected;
            for (auto b : stage.alternatives)
                if (b.front().generation == r.generation) selected = b;
            check(!selected.empty());
            if (mode == 1) dispatch(w, selected);
            else for (const auto& s : selected) dispatch(w, Batch(&s, 1));
        }
    }
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
    check(m.calls == (mode ? 4 : n - skip + 2) && m.received == m.calls * 36);
    std::cout << id << ',' << mode << ',' << n - skip << ',' << m.calls << ','
              << m.sent << ',' << m.received << ',' << ns << '\n';
    check(w.pool.probe(7, w.h, count(base + n)).status == MD_OK);
}

int main(int argc, char** argv) {
    check(argc == 2);
    {
        Worker slow(argv[1]);
        std::array steps{action(0)};
        std::array<Batch, 1> choices{steps};
        std::array stages{Stage{{"label", "slow"}, choices}};
        std::atomic_bool stop{false};
        auto r = run(slow.pool, 7, slow.h, stages, {1, 5}, stop);
        // The fake probe takes 30 ms. A lost reply must fence the lane.
        check(r.status == MD_UNKNOWN && r.verified == 0 && slow.meter->calls == 2);
        check(slow.pool.detach(slow.h).uncertain);
    }
    Worker a(argv[1]), b(argv[1]), c(argv[1]);
    Worker* workers[]{&a, &b, &c};
    std::cout << "id,mode,actions,worker_calls,request_bytes,reply_bytes,ns\n";
    unsigned base = 0;
    for (unsigned id = 0; id < 624; ++id) {
        unsigned n = 4 + 4 * ((id / 2) % 4);
        for (unsigned j = 0; j < 3; ++j) {
            auto mode = (id + j) % 3;
            trial(*workers[mode], mode, id, base, n);
        }
        base += n;
    }
    for (auto w : workers) {
        check(w->pool.close(7, w->h).status == MD_OK);
        check(!w->pool.detach(w->h).uncertain);
    }
}
