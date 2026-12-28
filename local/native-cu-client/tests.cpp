#include "fixture.hpp"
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

// Duplicate test_bounds.py's single truncation outside the client.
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
        worker.write(b, end);
    }
    void read(std::span<uint8_t> b, Clock::time_point end) {
        worker.read(b, end);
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
    Client c(worker);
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
        Client c(worker);
        check(c.bind(42,"Fixture").status == MD_OK);
        auto r = c.run(std::array{press(),text(value,1),press()});
        check(r.status == MD_UNKNOWN && r.cause == cause && r.verified == 1 && c.stopped());
        rejects<std::logic_error>([&]{ c.run(std::array{press()}); });
        rejects<std::logic_error>([&]{ c.close(); });
    }
    for (bool post : {false,true}) {
        Fixture worker(dir,true);
        Client c(worker);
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
    Client c(worker);
    check(c.bind(42,"Fixture").status == MD_OK);
    auto partial = c.run(std::array{press(),press()});
    check(partial.status == MD_STALE && partial.verified == 1 && c.probe(count(1)).status == MD_OK);
    check(c.run(std::array{text("delay",1)}).generation == G+3);
    check(c.probe({"label","regress"}).status == MD_UNKNOWN && c.stopped());
    std::cout << "PASS five uncertain prefixes, sticky cancellation, stale prefix, delayed change, regression\n";
}
enum class Fault { Id, Status, Cause, Count, Generation, Extra, Frame, Tree, Payload, Header, Write };
struct Corrupt {
    Fixture worker;
    Fault fault;
    int writes = 0;
    void write(const Bytes& b, Clock::time_point end) {
        worker.write(b,end);
        if (++writes == 2 && fault == Fault::Write) throw Unknown();
    }
    void read(std::span<uint8_t> b, Clock::time_point end) {
        if (writes != 2) return worker.read(b,end);
        if (fault == Fault::Header || (fault == Fault::Payload && b.size() != 36)) {
            worker.read(b.first(b.size()-1),end);
            uint8_t discarded;
            worker.read({&discarded,1},end);
            worker.stop();
            return worker.read(b.last(1),end);
        }
        worker.read(b,end);
        if (b.size() != 36) return;
        switch (fault) {
        case Fault::Id: ++b[0]; break;
        case Fault::Status: b[4] = 2; break;
        case Fault::Cause: b[8] = 1; break;
        case Fault::Count: b[12] = 0; break;
        case Fault::Generation: b[22] = 0; break;
        case Fault::Extra: b[24] = 4; break;
        case Fault::Frame: b[28] = 3; break;
        case Fault::Tree: b[27] = 255; break;
        default: break;
        }
    }
};
static void corrupt(const std::string& dir) {
    for (auto fault : {Fault::Id,Fault::Status,Fault::Cause,Fault::Count,Fault::Generation,
                       Fault::Extra,Fault::Frame,Fault::Tree,Fault::Payload,Fault::Header,Fault::Write}) {
        Corrupt io{Fixture(dir),fault};
        Client c(io);
        check(c.bind(42,"Fixture").status == MD_OK);
        rejects<Unknown>([&]{
            if (fault == Fault::Frame) c.frame(8);
            else if (fault == Fault::Tree || fault == Fault::Payload) c.tree(64);
            else c.run(std::array{press()});
        });
        check(c.stopped());
        rejects<std::logic_error>([&]{ c.run(std::array{press()}); });
        check(io.writes == 2);
    }
    Fixture worker(dir);
    uint8_t byte;
    rejects<Unknown>([&]{ worker.read({&byte,1},Clock::now()+std::chrono::milliseconds(10)); });
    worker.stop();
    rejects<Unknown>([&]{ worker.write(Bytes{0},Clock::now()+std::chrono::seconds(1)); });
    std::cout << "PASS 11 corrupted exchanges, no replay, idle deadline and closed socket\n";
}
int main(int argc, char** argv) try {
    if (argc == 1 && std::getenv("NATIVE_CU_ORACLE") && std::getenv("MD_ADAPTER") &&
        std::string(std::getenv("MD_ADAPTER")) == std::string(std::getenv("NATIVE_CU_ORACLE")) + "/md_fake.so") {
        execl("/bin/sh", "sh", "-c", "tee py.in | ./worker | tee py.out", static_cast<char*>(nullptr));
        return 2;
    }
    if (argc != 2) return 2;
    parity(argv[1]);
    observations(argv[1]);
    faults(argv[1]);
    corrupt(argv[1]);
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
