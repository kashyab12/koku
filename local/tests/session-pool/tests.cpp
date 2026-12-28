#include "session_pool.hpp"
#include <future>
#include <thread>
#include "pipes.hpp"
#include <algorithm>
#include <array>
#include <iostream>
#include <source_location>
#include <string_view>
#include <sys/wait.h>

using namespace native_cu;
constexpr uint64_t G = (1ULL << 53) + 1;

static void check(bool ok, std::source_location at = std::source_location::current()) {
    if (!ok) throw std::runtime_error("Failed line " + std::to_string(at.line()));
}
template<class E = std::logic_error, class F>
static void rejects(F f, std::source_location at = std::source_location::current()) {
    try { f(); } catch (const E&) { return; }
    check(false, at);
}

struct Pipe {
    int rd, wr;
    Pipe() {
        int pair[2];
        check(pipe(pair) == 0 && pair[0] > 2);
        rd = pair[0];
        wr = pair[1];
        for (int fd : pair) check(fcntl(fd, F_SETFD, FD_CLOEXEC) == 0);
    }
    static void drop(int& fd) {
        if (fd >= 0) ::close(fd);
        fd = -1;
    }
    ~Pipe() { drop(rd); drop(wr); }
};

struct Worker {
    Pipe in, out, marker;
    pid_t child;
    explicit Worker(const std::string& dir) {
        auto exe = dir + "/worker", adapter = "MD_ADAPTER=" + dir + "/md_fake.so";
        char* args[]{exe.data(), nullptr};
        char* env[]{adapter.data(), nullptr};
        child = fork();
        check(child >= 0);
        if (!child) {
            if (dup2(in.rd, 0) < 0 || dup2(out.wr, 1) < 0 || dup2(marker.wr, 2) < 0)
                _exit(2);
            execve(args[0], args, env);
            _exit(2);
        }
        Pipe::drop(in.rd);
        Pipe::drop(out.wr);
        Pipe::drop(marker.wr);
    }
    void waiting() {
        uint8_t b[8];
        Pipes(marker.rd, in.wr).read(b, Clock::now() + std::chrono::seconds(2));
        check(std::string_view(reinterpret_cast<char*>(b), 8) == "waiting\n");
    }
    int reap() {
        Pipe::drop(in.wr);
        int status;
        pid_t result;
        do { result = waitpid(child, &status, 0); } while (result < 0 && errno == EINTR);
        child = -1;
        return result > 0 && WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    }
    ~Worker() { if (child > 0) reap(); }
};


static Condition op(int n) { return {"label", "op", std::to_string(n)}; }
static Step press() { return {G, MD_PRESS, op(0), op(1), {"button", "Go"}}; }
static void workers(const char* dir) {
    Worker a(dir), b(dir);
    SessionPool<Pipes, 2> p;
    auto x = p.admit({1, 10, 100}, std::make_unique<Pipes>(a.out.rd, a.in.wr));
    auto y = p.admit({2, 20, 200}, std::make_unique<Pipes>(b.out.rd, b.in.wr));
    check(p.bind(1, x, 42, "Fixture").generation == G);
    check(p.bind(2, y, 42, "Fixture").generation == G);
    Step noop{G+1, MD_TEXT, op(1), op(7), {{}, {}, "noop"}};
    auto slow = p.plan(1, x, std::array{press(), noop, press()});
    auto fast = p.plan(2, y, std::array{press()});
    rejects([&]{ p.begin(2, y, slow); });
    p.begin(1, x, slow, 10000);
    a.waiting();
    rejects([&]{ p.close(1, x); });
    p.begin(2, y, fast);
    check(p.receive(2, y).verified == 1);
    check(p.close(2, y).status == MD_OK);
    rejects([&]{ p.cancel(2, x); });
    p.cancel(1, x);
    rejects([&]{ p.cancel(1, x); });
    auto r = p.receive(1, x);
    check(r.status == MD_UNKNOWN && r.cause == MD_CANCELLED && r.verified == 1);
    rejects([&]{ p.close(1, x); });
    check(p.detach(x).uncertain && !p.detach(y).uncertain);
    check(a.reap() == 0 && b.reap() == 0);
    p.release_after_cleanup(x);
    p.release_after_cleanup(y);
    std::cout << "PASS two v1 workers, peer verified and closed during wait, cancelled prefix 1/3, exits 0\n";
}

struct Script {
    unsigned writes = 0, id = 0, cmd = 0;
    bool drop = false, fail_write = false;
    std::promise<void> entered;
    std::future<void> gate;
    void write(const Bytes& b, Clock::time_point) {
        ++writes;
        if (fail_write) throw Unknown();
        if (b.size() == 8) {
            check(wire::get(b.data()+4) == id && cmd == wire::Run);
            return;
        }
        id = wire::get(b.data()+4);
        cmd = wire::get(b.data()+8);
        if (cmd == wire::Open) check(b.size() >= 28 && wire::get(b.data()+24) == 0);
    }
    void read(std::span<uint8_t> out, Clock::time_point end) {
        if (gate.valid()) {
            entered.set_value();
            if (gate.wait_until(end) != std::future_status::ready) throw Unknown();
            gate.get();
        }
        if (drop) throw Unknown();
        Bytes b;
        wire::word(b, id);
        wire::word(b, MD_OK);
        wire::word(b, 0);
        wire::word(b, cmd == wire::Run);
        wire::wide(b, cmd == wire::Close ? 0 : G);
        b.resize(36);
        check(out.size() == b.size());
        std::copy(b.begin(), b.end(), out.begin());
    }
};
using Pool = SessionPool<Script, 3>;
static auto add(Pool& p, unsigned agent, unsigned desktop) {
    auto h = p.admit({agent, desktop, agent}, std::make_unique<Script>());
    check(p.bind(agent, h, 42, "Fixture").status == MD_OK);
    return h;
}
static void finish(Pool& p, const Pool::Handle& h, bool uncertain = false) {
    check(p.detach(h).uncertain == uncertain);
    p.release_after_cleanup(h);
}

static void blocked() {
    Pool p;
    auto io = std::make_unique<Script>();
    auto& script = *io;
    auto x = p.admit({1, 10, 1}, std::move(io));
    check(!io);
    auto extra = std::make_unique<Script>();
    rejects<Pool::Busy>([&]{ p.admit({2, 20, 1}, std::move(extra)); });
    check(p.bind(1, x, 42, "Fixture").status == MD_OK);
    auto y = add(p, 2, 10), z = add(p, 3, 20);
    rejects<Pool::Busy>([&]{ p.admit({4, 30, 4}, std::move(extra)); });
    check(bool(extra));
    auto plan = p.plan(1, x, std::array{press()});
    rejects([&]{ p.begin(2, x, plan); });
    rejects([&]{ p.begin(1, x, plan, 0); });
    check(script.writes == 1);
    p.begin(1, x, plan);
    std::promise<void> resume;
    script.gate = resume.get_future();
    auto entered = script.entered.get_future();
    auto read = std::async(std::launch::async, [&]{ return p.receive(1, x); });
    check(entered.wait_for(std::chrono::seconds(2)) == std::future_status::ready);
    rejects<Pool::Busy>([&]{ p.cancel(1, x); });
    rejects<Pool::Busy>([&]{ p.probe(2, y, op(0)); });
    p.revoke(x);
    rejects<Pool::Busy>([&]{ p.detach(x); });
    rejects([&]{ p.release_after_cleanup(x); });
    p.begin(3, z, p.plan(3, z, std::array{press()}));
    check(p.receive(3, z).verified == 1);
    resume.set_value();
    check(read.get().verified == 1);
    rejects([&]{ p.close(1, x); });
    finish(p, x);
    auto next = p.admit({1, 10, 1}, std::move(extra));
    rejects([&]{ p.bind(1, x, 42, "Fixture"); });
    rejects([&]{ p.revoke(x); });
    check(p.bind(1, next, 42, "Fixture").status == MD_OK);
    rejects([&]{ p.begin(1, next, plan); });
    finish(p, next);
    finish(p, y);
    finish(p, z);
    std::cout << "PASS blocked read, independent progress, revoke, cap, stale handle and plan\n";
}

static void background() {
    Pool p;
    auto io = std::make_unique<Script>();
    auto& script = *io;
    using I = Pool::Isolation;
    for (auto scope : {I{}, I::shared, static_cast<I>(99)}) {
        rejects<std::invalid_argument>([&]{ p.admit_background({1, 10, 1}, std::move(io), scope); });
        check(io && !script.writes);
    }
    auto h = p.admit_background({1, 10, 1}, std::move(io), I::host_isolated);
    check(p.bind(1, h, 42, "Fixture").status == MD_OK);
    for (auto kind : {MD_CLICK, MD_DRAG, MD_SCROLL, MD_KEY, MD_TEXT, MD_MOVE, static_cast<md_op>(0)}) {
        auto blocked = press();
        blocked.op = kind;
        rejects<std::invalid_argument>([&]{ p.plan(1, h, std::array{press(), blocked}); });
    }
    Step key{G, MD_KEY, op(0), op(1), {{}, {}, "Control+V"}};
    Step set{G, MD_SET, op(0), op(1), {"textbox", "Field", "value"}};
    auto ordinary = add(p, 2, 20);
    auto foreign = p.plan(2, ordinary, std::array{key});
    rejects([&]{ p.begin(1, h, foreign); });
    auto bad = set;
    bad.target.role = "button";
    rejects<std::invalid_argument>([&]{ p.plan(1, h, std::array{bad}); });
    for (auto step : {set, press()}) {
        auto malformed = step;
        malformed.target.name.reset();
        rejects<std::invalid_argument>([&]{ p.plan(1, h, std::array{malformed}); });
        malformed = step;
        malformed.x2 = 1;
        rejects<std::invalid_argument>([&]{ p.plan(1, h, std::array{malformed}); });
        malformed = step;
        malformed.target.expected = step.op == MD_SET ? Text{} : Text{"payload"};
        rejects<std::invalid_argument>([&]{ p.plan(1, h, std::array{malformed}); });
    }
    auto plan = p.plan(1, h, std::array{set});
    rejects([&]{ p.begin(2, h, plan); });
    check(script.writes == 1);
    p.begin(1, h, plan);
    check(p.receive(1, h).verified == 1);
    auto next = p.plan(1, h, std::array{press()});
    p.revoke(h);
    rejects([&]{ p.begin(1, h, next); });
    check(script.writes == 2);
    finish(p, h);
    finish(p, ordinary);
    std::cout << "PASS background admission, mixed plans, zero flags, ownership and revoke\n";
}

enum class Fault { lost, write, cancel_write, abandoned, cancel_won_by_run, close };
static void fault(Fault f, bool background) {
    Pool p;
    auto io = std::make_unique<Script>();
    auto& script = *io;
    auto x = background
        ? p.admit_background({1, 10, 1}, std::move(io), Pool::Isolation::host_isolated)
        : p.admit({1, 10, 1}, std::move(io));
    check(p.bind(1, x, 42, "Fixture").status == MD_OK);
    auto y = add(p, 2, 10);
    auto plan = p.plan(1, x, std::array{press()});
    if (f == Fault::write) {
        script.fail_write = true;
        rejects<Unknown>([&]{ p.begin(1, x, plan); });
    } else if (f == Fault::close) {
        script.drop = true;
        rejects<Unknown>([&]{ p.close(1, x); });
    } else {
        p.begin(1, x, plan);
        if (f == Fault::cancel_write) {
            script.fail_write = true;
            rejects<Unknown>([&]{ p.cancel(1, x); });
        } else if (f == Fault::abandoned) {
            p.revoke(x);
        } else {
            p.cancel(1, x);
            rejects<Pool::Busy>([&]{ p.probe(2, y, op(0)); });
            if (f == Fault::lost) {
                script.drop = true;
                rejects<Unknown>([&]{ p.receive(1, x); });
            } else {
                check(p.receive(1, x).verified == 1);
                rejects([&]{ p.plan(1, x, std::array{press()}); });
                check(p.close(1, x).status == MD_OK);
            }
        }
    }
    unsigned count = script.writes;
    rejects([&]{ p.receive(1, x); });
    rejects([&]{ p.close(1, x); });
    rejects([&]{ p.begin(1, x, plan); });
    check(script.writes == count);
    auto retired = p.detach(x);
    check(retired.uncertain == (f != Fault::cancel_won_by_run));
    rejects([&]{ p.detach(x); });
    rejects<Pool::Busy>([&]{ p.admit({3, 30, 1}, std::make_unique<Script>()); });
    if (retired.uncertain) rejects<Pool::Busy>([&]{ p.probe(2, y, op(0)); });
    retired.transport.reset();
    p.release_after_cleanup(x);
    check(p.probe(2, y, op(0)).status == MD_OK);
    finish(p, y);
}

static void contend() {
    Pool p;
    auto x = add(p, 1, 10), y = add(p, 2, 10);
    for (int i = 0; i < 128; ++i) {
        auto left = p.plan(1, x, std::array{press()});
        auto right = p.plan(2, y, std::array{press()});
        std::promise<void> start;
        auto gate = start.get_future().share();
        auto attempt = [&](unsigned a, const auto& h, const auto& plan) {
            gate.wait();
            try { p.begin(a, h, plan); return true; }
            catch (const std::logic_error&) { return false; }
        };
        auto other = std::async(std::launch::async, [&]{ return attempt(2, y, right); });
        start.set_value();
        bool first = attempt(1, x, left);
        check(first != other.get());
        auto loser = first ? 2 : 1;
        auto h = first ? y : x;
        check(p.receive(first ? 1 : 2, first ? x : y).verified == 1);
        rejects([&]{ p.plan(loser, h, std::array{press()}); });
        check(p.probe(loser, h, op(0)).status == MD_OK);
        rejects([&]{ p.begin(loser, h, first ? right : left); });
    }
    finish(p, x);
    finish(p, y);
    std::cout << "PASS 128 same-desktop races, one winner each, fresh peer probe required\n";
}

int main(int argc, char** argv) {
    check(argc == 2);
    workers(argv[1]);
    blocked();
    contend();
    background();
    for (auto f : {Fault::lost, Fault::write, Fault::cancel_write, Fault::abandoned,
                   Fault::cancel_won_by_run, Fault::close}) {
        fault(f, false);
        fault(f, true);
    }
    std::cout << "PASS six terminal paths, sizeof(pool of 3) " << sizeof(Pool) << "\n";
}
