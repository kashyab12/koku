#include "stdio.hpp"
#include <cassert>
#include <sstream>
#include <thread>
#include <vector>

using koku::harness::Observer;

int main() {
    int calls = 0;
    Observer session([&](std::size_t cap) {
        assert(cap == Observer::limit);
        ++calls;
        return "[]";
    });
    assert(session.observe() == "[]");
    assert(session.observe() == "[]");
    session.revoke();
    session.revoke();
    assert(!session.observe() && calls == 2);

    Observer interrupted([&](std::size_t) {
        std::thread revoke([&] { interrupted.revoke(); });
        revoke.join();
        return "[]";
    });
    assert(!interrupted.observe());

    for (std::string bad : std::vector<std::string>{
        "", "{}", "[1]", "[{}]", "[", "[]\xff", R"([{"role":"","name":"","name":""}])",
        R"([{"role":"","name":"","value":1}])", "[]" + std::string(Observer::limit-1, ' ')}) {
        calls = 0;
        Observer invalid([&](std::size_t) { ++calls; return bad; });
        std::ostringstream output;
        assert(koku::harness::once(invalid, output) == 1 && output.str().empty());
        assert(!invalid.observe() && calls == 1);
    }
    Observer full([](std::size_t cap) { return "[]" + std::string(cap-2, ' '); });
    assert(full.observe()->size() == Observer::limit);
    std::string escaped = R"([{"role":"row","name":"a\"b\\c\n✓","value":"42"}])";
    Observer healthy([&](std::size_t) { return escaped; });
    std::istringstream input(
        R"({"jsonrpc":"2.0","method":"initialize","id":1,"params":{"clientInfo":{"name":"x","version":"1"},"capabilities":{},"protocolVersion":"2025-11-25"}})" "\n"
        R"({"jsonrpc":"2.0","method":"notifications/initialized"})" "\n"
        R"({"jsonrpc":"2.0","method":"tools/call","id":2,"params":{"name":"observe_tree"}})" "\n");
    std::ostringstream output;
    assert(koku::harness::serve(healthy, input, output) == 0);
    std::istringstream lines(output.str());
    std::string line;
    assert(std::getline(lines, line) && std::getline(lines, line));
    simdjson::dom::parser parser;
    auto result = parser.parse(line).value();
    assert(result["result"]["content"].at(0)["text"].get_string().value() == escaped);

    Observer failed([](std::size_t) -> std::string { throw 42; });
    assert(!failed.observe());
}
