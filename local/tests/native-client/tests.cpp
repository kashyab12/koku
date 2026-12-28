#include "pipes.hpp"
#include <filesystem>
#include <sys/wait.h>
#include <string_view>
#include <array>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <source_location>

using namespace native_cu;
constexpr uint64_t G = (1ULL << 53) + 1;

static void check(bool ok, std::source_location loc = std::source_location::current()) {
    if (!ok) throw std::runtime_error("check failed at line " + std::to_string(loc.line()));
}
template<class Error, class F>
static void rejects(F f, std::source_location loc = std::source_location::current()) {
    try { f(); } catch (const Error&) { return; }
    check(false,loc);
}
static Condition op(int n) { return {"label", "op", std::to_string(n)}; }
static Condition count(int n) { return {"label", "count", std::to_string(n)}; }
static Step press() { return {G, MD_PRESS, op(0), op(1), {"button", "Go"}}; }
static Step text(std::string v, int prev = 0) {
    return {G + prev, MD_TEXT, op(prev), op(7), {{}, {}, v}};
}

struct Pipe {
    int rd, wr;
    Pipe() {
        int fds[2];
        check(pipe(fds) == 0 && fds[0] > 2);
        rd = fds[0];
        wr = fds[1];
    }
    Pipe(const Pipe&) = delete;
    Pipe& operator=(const Pipe&) = delete;
    static void drop(int& fd) {
        if (fd >= 0) ::close(fd);
        fd = -1;
    }
    ~Pipe() { drop(rd); drop(wr); }
};

struct Fixture {
    Pipe in, out, marker;
    Pipes io{out.rd, in.wr};
    pid_t child;
    explicit Fixture(const std::string& dir, bool capture = false) {
        std::string exe = dir + "/worker", adapter = "MD_ADAPTER=" + dir + "/md_fake.so";
        char* args[]{exe.data(), nullptr};
        char* env[]{adapter.data(), nullptr};
        child = fork();
        check(child >= 0);
        if (!child) {
            if (dup2(in.rd, 0) < 0 || dup2(out.wr, 1) < 0 ||
                (capture && dup2(marker.wr, 2) < 0)) _exit(2);
            for (int fd : {in.rd,in.wr,out.rd,out.wr,marker.rd,marker.wr}) ::close(fd);
            execve(args[0], args, env);
            _exit(2);
        }
        Pipe::drop(in.rd);
        Pipe::drop(out.wr);
        Pipe::drop(marker.wr);
    }
    ~Fixture() {
        kill(child, SIGKILL);
        while (waitpid(child, nullptr, 0) < 0 && errno == EINTR) {}
    }
    void waiting() {
        uint8_t b[8];
        Pipes(marker.rd, in.wr).read(b, Clock::now() + std::chrono::seconds(2));
        check(std::string_view(reinterpret_cast<char*>(b), 8) == "waiting\n");
    }
};

// Match the recorded bounds stream, including its deliberately truncated batch.
struct Capture {
    Fixture worker;
    std::ofstream requests, replies;
    unsigned sent = 0;
    explicit Capture(const std::string& dir) : worker(dir), requests(dir+"/cpp.in"), replies(dir+"/cpp.out") {}
    void write(Bytes b, Clock::time_point end) {
        if (++sent == 2) {
            b.pop_back();
            auto n = b.size() - 8;
            for (int i = 0; i < 4; ++i) b[i] = uint8_t(n >> (8*i));
        }
        requests.write(reinterpret_cast<const char*>(b.data()), b.size());
        worker.io.write(b, end);
    }
    void read(std::span<uint8_t> b, Clock::time_point end) {
        worker.io.read(b, end);
        replies.write(reinterpret_cast<const char*>(b.data()), b.size());
    }
};
static void parity(const std::string& dir) {
    Capture capture(dir);
    Client c(capture);
    check(c.bind(42, "Fixture").generation == G);
    std::vector<Step> batch;
    int previous = 0;
    for (int i = 0; i < 32; ++i) {
        auto action = i%2 ? MD_SET : MD_PRESS;
        batch.push_back({G+i, action, op(previous), op(action),
                         {"button", "Go", i%2 ? Text("") : Text{}}});
        previous = action;
    }
    check(c.run(batch).status == MD_REFUSED);
    check(c.probe(count(0)).status == MD_OK);
    auto r = c.run(batch);
    check(r.status == MD_OK && r.verified == 32 && !r.cause && r.generation == G+32);
    check(c.probe(count(32)).status == MD_OK);
    check(capture.requests.flush().good() && capture.replies.flush().good());
    std::cout << "PASS malformed last slot, 0 sends, then 32 verified\n";
}

static void observations(const std::string& dir) {
    Fixture worker(dir);
    Client c(worker.io);
    check(c.bind(42, "Other").status == MD_REFUSED);
    check(c.bind(42, "Fixture").generation == G);
    c.begin_wait(G);
    rejects<std::logic_error>([&]{ c.tree(64); });
    check(c.receive().status == MD_TIMEOUT);
    c.begin_wait(G-1);
    check(c.receive().generation == G);
    auto t = c.tree(0);
    check(t.status == MD_UNMET && t.used && t.data.empty());
    check(c.tree(t.used).data.size() == t.used);
    auto f = c.frame(7);
    check(f.status == MD_UNMET && f.width == 2 && f.height == 1 && f.data.empty());
    check(c.frame(8).data == Bytes{'B','G','R','A',0,13,10,'!'});
    rejects<std::invalid_argument>([&]{ c.tree(4194305); });
    rejects<std::invalid_argument>([&]{ c.frame(67108865); });
    rejects<std::invalid_argument>([&]{ c.run({}); });
    rejects<std::invalid_argument>([&]{ c.run(std::vector<Step>(33, press())); });
    rejects<std::invalid_argument>([&]{ c.run(std::array{text(std::string(1048576,'x'))}); });
    rejects<std::invalid_argument>([&]{ c.run(std::array{text(std::string("a\0b",3))}); });
    rejects<std::invalid_argument>([&]{ c.begin_wait(0,60001); });
    check(c.run(std::array{text("unsupported")}).status == MD_UNSUPPORTED);
    auto bad = press();
    bad.before = op(5);
    check(c.run(std::array{bad}).status == MD_UNMET);
    bad.before = {"label","race"};
    check(c.run(std::array{bad}).status == MD_STALE);
    check(c.probe(count(0)).status == MD_OK);
    check(c.probe({"label","torn"}).status == MD_OK);
    auto torn = c.tree(64);
    check(torn.status == MD_STALE && torn.data.empty());
    check(c.close().status == MD_OK);
    check(c.bind(42, "1080p").generation == G);
    auto large = c.frame(8294400);
    check(large.data.size() == 8294400 && large.data.front() == 42 && large.data.back() == 42);
    check(c.close().status == MD_OK);
    check(c.bind(42,"Fixture").generation == G);
    Step steps[]{
        press(), {G+1,MD_SET,op(1),op(2),{"button","Go",""}},
        {G+2,MD_CLICK,op(2),op(3),{},2,3}, {G+3,MD_DRAG,op(3),op(4),{},2,3,5,6},
        {G+4,MD_SCROLL,op(4),op(5),{},2,3,-4,5},
        {G+5,MD_KEY,op(5),op(6),{{},{},"Control+A"}},
        {G+6,MD_TEXT,op(6),op(7),{{},{},"🐟\t\n"}},
        {G+7,MD_MOVE,op(7),op(8),{},2,3}};
    check(c.run(steps).verified == 8 && c.probe(count(8)).status == MD_OK);
    auto big = text(std::string(1000000, 'x'), 8);
    check(c.run(std::array{big}).verified == 1 && c.probe(count(9)).status == MD_OK);
    std::cout << "PASS wait, bounds, torn read, BGRA, 1080p, rebind, all operations\n";
}
static void faults(const std::string& dir) {
    for (auto [value, cause] : {std::pair{"lost",MD_UNKNOWN}, {"late",MD_TIMEOUT},
                               {"blind",MD_REFUSED}, {"noop",MD_TIMEOUT}, {"fleeting",MD_TIMEOUT}}) {
        Fixture worker(dir);
        Client c(worker.io);
        check(c.bind(42,"Fixture").status == MD_OK);
        auto r = c.run(std::array{press(),text(value,1),press()});
        check(r.status == MD_UNKNOWN && r.cause == cause && r.verified == 1 && c.stopped());
        rejects<std::logic_error>([&]{ c.run(std::array{press()}); });
        rejects<std::logic_error>([&]{ c.close(); });
    }
    for (bool post : {false,true}) {
        Fixture worker(dir,true);
        Client c(worker.io);
        check(c.bind(42,"Fixture").status == MD_OK);
        if (post) c.begin_run(std::array{text("noop")},10000);
        else c.begin_wait(G,10000);
        worker.waiting();
        c.cancel();
        rejects<std::logic_error>([&]{ c.cancel(); });
        auto r = c.receive();
        if (post) check(r.status == MD_UNKNOWN && r.cause == MD_CANCELLED && c.stopped());
        else check(r.status == MD_CANCELLED && c.probe(count(0)).status == MD_CANCELLED);
    }
    Fixture worker(dir);
    Client c(worker.io);
    check(c.bind(42,"Fixture").status == MD_OK);
    auto partial = c.run(std::array{press(),press()});
    check(partial.status == MD_STALE && partial.verified == 1 && c.probe(count(1)).status == MD_OK);
    check(c.run(std::array{text("delay",1)}).generation == G+3);
    check(c.probe({"label","regress"}).status == MD_UNKNOWN && c.stopped());
    std::cout << "PASS five uncertain prefixes, sticky cancellation, stale prefix, delayed change, regression\n";
}
static void transport() {
    using namespace std::chrono_literals;
    {
        Pipe in, out;
        Pipes io(out.rd, in.wr);
        uint8_t byte;
        auto start = Clock::now();
        rejects<Unknown>([&]{ io.read({&byte,1}, start + 20ms); });
        check(Clock::now() >= start + 20ms);
        Bytes large(4194304);
        start = Clock::now();
        rejects<Unknown>([&]{ io.write(large, start + 20ms); });
        check(Clock::now() >= start + 20ms);
    }
    for (int length : {-1, 35, 73, 74}) {
        Pipe in, out;
        Pipes io(out.rd, in.wr);
        Client c(io);
        // OPEN then TREE with a two-byte body. Close before the client reads.
        Bytes reply(74);
        reply[0] = reply[4] = reply[16] = 1;
        reply[36] = reply[60] = 2;
        reply[40] = reply[52] = 1;
        reply[72] = '[';
        reply[73] = ']';
        if (length == -1) Pipe::drop(in.rd);
        else check(::write(out.wr, reply.data(), length) == length);
        Pipe::drop(out.wr);
        auto exchange = [&] {
            check(c.bind(42,"Fixture").status == MD_OK);
            check(c.tree(2).data == Bytes{'[',']'});
        };
        if (length == 74) exchange();
        else {
            rejects<Unknown>(exchange);
            check(c.stopped());
            rejects<std::logic_error>(exchange);
        }
    }
    std::cout << "PASS idle and full pipe deadlines, broken pipe, short header/body, buffered EOF\n";
}

int main() {
    alarm(30);
    transport();
    const auto dir = std::filesystem::current_path().string();
    parity(dir);
    observations(dir);
    faults(dir);
}
