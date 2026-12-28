#include "session.hpp"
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
    Pipes io{out.rd, in.wr};
    Session<Pipes> session{io};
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
// Exercise both sides of a cancellation race without scheduling assumptions.
struct Script {
    bool lose;
    unsigned writes = 0, reads = 0;
    void write(const Bytes& b, Clock::time_point) {
        ++writes;
        if (writes == 3) check(b.size() == 8 && wire::get(b.data()+4) == 2);
        else check(wire::get(b.data()+8) == (writes == 1 ? wire::Open :
                                            writes == 2 ? wire::Run : wire::Close));
    }
    void read(std::span<uint8_t> out, Clock::time_point) {
        if (++reads == 2 && lose) throw Unknown();
        Bytes b;
        wire::word(b, reads);
        wire::word(b, MD_OK);
        wire::word(b, 0);
        wire::word(b, reads == 2);
        wire::wide(b, reads == 3 ? 0 : G + reads - 1);
        b.resize(36);
        check(out.size() == b.size());
        std::copy(b.begin(), b.end(), out.begin());
    }
};

static void race(bool lose) {
    Script io{lose};
    Session s(io);
    check(s.bind(42, "Fixture").status == MD_OK);
    auto p = s.plan(std::array{press()});
    s.begin(p);
    s.cancel();
    if (lose) rejects<Unknown>([&]{ s.receive(); });
    else {
        auto r = s.receive();
        check(r.status == MD_OK && r.verified == 1);
    }
    rejects([&]{ s.receive(); });
    rejects([&]{ s.run(p); });
    rejects([&]{ s.probe(op(1)); });
    if (lose) rejects([&]{ s.close(); });
    else check(s.close().status == MD_OK);
    check(io.writes == (lose ? 3u : 4u));
    std::cout << "PASS cancelled with " << (lose ? "lost" : "successful")
              << " receipt, writes " << io.writes << "\n";
}

static Step text(std::string value) {
    return {G+1, MD_TEXT, op(1), op(7), {{}, {}, value}};
}

static void concurrent(const char* dir) {
    Worker a(dir), b(dir);
    auto& x = a.session;
    auto& y = b.session;
    rejects([&]{ x.plan(std::array{press()}); });
    check(x.bind(42, "Fixture").generation == G && y.bind(42, "Fixture").generation == G);
    rejects([&]{ x.bind(42, "Fixture"); });
    rejects([&]{ x.plan({}); });
    rejects([&]{ x.plan(std::vector<Step>(33, press())); });
    rejects([&]{ x.plan(std::array{text("wrong generation")}); });
    auto slow = x.plan(std::array{press(), text("noop"), press()});
    rejects([&]{ y.begin(slow); });
    auto steps = std::array{press(), text("hello")};
    auto fast = y.plan(steps);
    steps[1] = text("lost");
    x.begin(slow, 10000);
    a.waiting();
    rejects([&]{ x.close(); });
    rejects([&]{ x.begin(slow); });
    auto r = y.run(fast);
    check(r.id == 2 && r.status == MD_OK && r.verified == 2 && r.generation == G+2);
    rejects([&]{ y.begin(fast); });
    x.cancel();
    rejects([&]{ x.cancel(); });
    auto cancelled = x.receive();
    check(cancelled.status == MD_UNKNOWN && cancelled.cause == MD_CANCELLED &&
          cancelled.verified == 1 && !x.can_close());
    rejects([&]{ x.begin(slow); });
    rejects([&]{ x.close(); });
    check(a.reap() == 0);
    check(y.probe({"label","count","2"}).status == MD_OK);
    Step next{G+2, MD_PRESS, op(7), op(1), {"button","Go"}};
    auto old = y.plan(std::array{next});
    check(y.probe(op(7)).status == MD_OK);
    rejects([&]{ y.begin(old); });
    check(y.run(y.plan(std::array{next})).verified == 1);
    check(y.close().status == MD_OK);
    rejects([&]{ y.bind(42, "Fixture"); });
    check(b.reap() == 0);
    std::cout << "PASS concurrent workers, isolated plans, cancellation after 1, peer verified 2+1, both exited 0\n";
}

static void partial(const char* dir, bool lost) {
    Worker worker(dir);
    auto& s = worker.session;
    check(s.bind(42, "Fixture").status == MD_OK);
    auto p = s.plan(std::array{press(), lost ? text("lost") : press(), text("suffix")});
    auto r = s.run(p);
    check(r.status == (lost ? MD_UNKNOWN : MD_STALE) && r.verified == 1 &&
          r.cause == (lost ? MD_UNKNOWN : 0));
    rejects([&]{ s.run(p); });
    rejects([&]{ s.plan(std::array{text("suffix")}); });
    rejects([&]{ s.probe(op(1)); });
    if (lost) rejects([&]{ s.close(); });
    else check(s.close().status == MD_OK);
    check(worker.reap() == 0);
    std::cout << "PASS prefix 1/3 status " << r.status << " cause " << r.cause << ", exited 0\n";
}

int main(int argc, char** argv) {
    try {
        check(argc == 2);
        race(true);
        race(false);
        concurrent(argv[1]);
        partial(argv[1], false);
        partial(argv[1], true);
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
