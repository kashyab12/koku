#include "../native-cu-client/fixture.hpp"
#include <algorithm>
#include <array>
#include <fstream>
#include <filesystem>
#include <iostream>
#include <source_location>

using namespace native_cu;
constexpr uint64_t G = (1ULL << 53) + 1;

static void check(bool ok, std::source_location loc = std::source_location::current()) {
    if (!ok) throw std::runtime_error("parity.cpp line " + std::to_string(loc.line()));
}

static Bytes take(std::istream& in, size_t n) {
    check(n <= 1048576);
    Bytes b(n);
    check(bool(in.read(reinterpret_cast<char*>(b.data()), n)));
    return b;
}

struct Exchange {
    Bytes request, reply;
    bool cancel = false;
};

// Index the sequential part of test_worker.check through the second cancellation.
// Skip invalid client operations and recovery calls by selecting explicit IDs below.
static std::array<Exchange,94> load() {
    std::ifstream in("py.in"), out("py.out");
    std::array<Exchange,94> trace{};
    for (uint32_t i = 1; i < trace.size(); ++i) {
        auto& e = trace[i];
        e.request = take(in,8);
        check(wire::get(e.request.data()+4) == i);
        auto body = take(in,wire::get(e.request.data()));
        check(body.size() >= 12);
        e.request.insert(e.request.end(),body.begin(),body.end());
        if (i == 89 || i == 93) {
            auto b = take(in,8);
            check(!wire::get(b.data()) && wire::get(b.data()+4) == i);
            e.cancel = true;
        }
        e.reply = take(out,36);
        check(wire::get(e.reply.data()) == i);
        if (wire::get(e.reply.data()+4) == MD_OK) {
            auto data = take(out,wire::get(e.reply.data()+24));
            e.reply.insert(e.reply.end(),data.begin(),data.end());
        }
    }
    return trace;
}

struct Compare {
    Fixture worker;
    const std::array<Exchange,94>& trace;
    std::vector<unsigned> ids;
    unsigned index = 0, binding = 0;
    size_t offset = 0;
    bool cancel = false;

    void write(const Bytes& b, Clock::time_point end) {
        if (cancel) {
            check(b.size() == 8 && !wire::get(b.data()) && wire::get(b.data()+4) == index);
            worker.waiting();
            cancel = false;
        } else {
            if (index) check(offset == trace.at(ids.at(index-1)).reply.size());
            const auto& e = trace.at(ids.at(index++));
            const auto& p = e.request;
            check(b.size() == p.size() && wire::get(b.data()+4) == index);
            check(wire::get(b.data()+16) == binding);
            check(wire::get(p.data()+16) == (binding ? ids.at(binding-1) : 0));
            check(std::equal(b.begin(),b.begin()+4,p.begin()) &&
                  std::equal(b.begin()+8,b.begin()+16,p.begin()+8) &&
                  std::equal(b.begin()+20,b.end(),p.begin()+20));
            if (wire::get(e.reply.data()+4) == MD_OK) {
                if (wire::get(p.data()+8) == wire::Open) binding = index;
                if (wire::get(p.data()+8) == wire::Close) binding = 0;
            }
            offset = 0;
            cancel = e.cancel;
        }
        worker.write(b,end);
    }
    void read(std::span<uint8_t> b, Clock::time_point end) {
        check(!cancel);
        const auto& p = trace.at(ids.at(index-1)).reply;
        check(offset+b.size() <= p.size());
        worker.read(b,end);
        if (!offset) {
            check(b.size() == 36 && wire::get(b.data()) == index);
            b = b.subspan(4);
            offset = 4;
        }
        check(std::equal(b.begin(),b.end(),p.begin()+offset));
        offset += b.size();
    }
    void done() const {
        check(index == ids.size() && !cancel && offset == trace.at(ids.back()).reply.size());
        std::cout << "PASS oracle IDs";
        for (auto id : ids) std::cout << ' ' << id;
        std::cout << '\n';
    }
};

static Condition op(int i) { return {"label","op",std::to_string(i)}; }
static Step text(uint64_t g, const char* value, int prev = 0) {
    return {g, MD_TEXT, op(prev), op(7), {{},{},value}};
}
int main() try {
    const auto trace = load();
    const std::string dir = std::filesystem::current_path();
    Step steps[]{
        {G,MD_PRESS,op(0),op(1),{"button","Go"}},
        {G+1,MD_SET,op(1),op(2),{"button","Go",""}},
        {G+2,MD_CLICK,op(2),op(3),{},2,3}, {G+3,MD_DRAG,op(3),op(4),{},2,3,5,6},
        {G+4,MD_SCROLL,op(4),op(5),{},2,3,-4,5},
        {G+5,MD_KEY,op(5),op(6),{{},{},"Control+A"}},
        {G+6,MD_TEXT,op(6),op(7),{{},{},"🐟\t\n"}},
        {G+7,MD_MOVE,op(7),op(8),{},2,3}};
    {
        Compare io{Fixture(dir),trace,{2,5,7,8,9,10,11,12,13,15,16,18,19,21,26,27,28,29,30,31,32,33,34,35,36}};
        Client c(io);
        auto bind = [&]{ check(c.bind(42,"Fixture").generation == G); };
        auto count = [&](int n){ check(c.probe({"label","count",std::to_string(n)}).status == MD_OK); };
        check(c.bind(42,"Other").status == MD_REFUSED);
        bind();
        c.begin_wait(); check(c.receive().generation == G);
        c.begin_wait(G); check(c.receive().status == MD_TIMEOUT);
        c.begin_wait(G-1); check(c.receive().generation == G);
        check(c.probe({"label","op"}).status == MD_OK);
        check(c.probe({"label","op",""}).status == MD_UNMET);
        auto t = c.tree(0);
        check(t.status == MD_UNMET && t.used == 30 && t.data.empty());
        auto tree = c.tree(t.used);
        check(std::string(tree.data.begin(),tree.data.end()) == R"([{"role":"label","name":"op"}])");
        auto f = c.frame(7);
        check(f.status == MD_UNMET && f.width == 2 && f.height == 1 && f.data.empty());
        check(c.frame(8).data == Bytes{'B','G','R','A',0,13,10,'!'});
        check(c.run(std::array{text(G+1,"bad")}).status == MD_STALE);
        check(c.run(std::array{text(G,"bad",1)}).status == MD_UNMET);
        check(c.run(std::array{text(G,"unsupported")}).status == MD_UNSUPPORTED);
        count(0);
        auto r = c.run(steps);
        check(r.status == MD_OK && r.generation == G+8 && r.verified == 8);
        count(8);
        check(c.close().status == MD_OK);
        bind();
        check(c.run(std::array{text(G,"delay")}).generation == G+2);
        check(c.close().status == MD_OK);
        bind();
        r = c.run(std::array{steps[0],steps[2]});
        check(r.status == MD_STALE && r.verified == 1);
        count(1);
        check(c.close().status == MD_OK);
        io.done();
    }
    unsigned id = 47;
    for (auto [fault,cause] : {std::pair{"lost",MD_UNKNOWN},{"late",MD_TIMEOUT},
                              {"blind",MD_REFUSED},{"noop",MD_TIMEOUT},{"fleeting",MD_TIMEOUT}}) {
        Compare io{Fixture(dir),trace,{id,id+1}};
        Client c(io);
        check(c.bind(42,"Fixture").generation == G);
        auto r = c.run(std::array{steps[0],text(G+1,fault,1),steps[2]});
        check(r.status == MD_UNKNOWN && r.cause == cause && r.verified == 1 && c.stopped());
        io.done();
        id += 7;
    }
    for (bool post : {false,true}) {
        Compare io{Fixture(dir,true),trace,post ? std::vector<unsigned>{92,93} : std::vector<unsigned>{88,89,90}};
        Client c(io);
        check(c.bind(42,"Fixture").generation == G);
        if (post) c.begin_run(std::array{text(G,"noop")},10000);
        else c.begin_wait(G,10000);
        c.cancel();
        auto r = c.receive();
        if (post) check(r.status == MD_UNKNOWN && r.cause == MD_CANCELLED && c.stopped());
        else {
            check(r.status == MD_CANCELLED && !r.cause);
            c.begin_wait();
            check(c.receive().status == MD_CANCELLED);
        }
        io.done();
    }
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
