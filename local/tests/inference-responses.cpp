#include "../../components/inference/responses.hpp"
#include <cassert>

using namespace mako::inference;
using namespace mako::inference::responses;
using namespace std::literals;

constexpr Observation basis{1, 2, 3, 4, 100, 50};
constexpr GeneratedFrame fresh{{1, 2, 3, 5, 100, 50}, "AA==", true};
const auto sample = R"({
    "object":"response","id":"r","status":"completed","error":null,"incomplete_details":null,
    "output":[{"type":"computer_call","id":"item","status":"completed","call_id":"call",
    "pending_safety_checks":[],"actions":[{"type":"click","button":"left","x":99,"y":0}]}]
})"s;

std::string change(std::string from, std::string to) {
    return std::string(sample).replace(sample.find(from), from.size(), to);
}

void denied(std::string json) {
    Exchange exchange;
    assert(exchange.begin(basis));
    auto result = exchange.finish(1, json);
    assert(!result || std::holds_alternative<Refusal>(assess(basis, *result)));
    assert(!exchange.feedback(fresh));
    assert(!exchange.finish(1, sample));
    assert(!exchange.begin(basis));
}

int main() {
    Exchange exchange;
    assert(exchange.begin(basis));
    assert(!exchange.begin(basis));
    assert(!exchange.finish(2, sample));
    auto reply = exchange.finish(1, sample).value();
    assert(std::get<PrimaryClick>(assess(basis, reply)).x == 99);
    assert(std::get<Refusal>(assess(fresh.source, reply)) == Refusal::stale);
    assert(!exchange.finish(1, sample));
    auto next = basis;
    ++next.request;
    assert(!exchange.begin(next));
    auto other = fresh;
    other.source.request++;
    assert(!exchange.feedback(other));
    auto json = exchange.feedback(fresh).value();
    assert(!exchange.feedback(fresh));
    simdjson::dom::parser parser;
    auto item = parser.parse(json).value();
    assert(item["call_id"].get_string().value() == "call");
    assert(item["type"].get_string().value() == "computer_call_output");
    assert(item["output"]["type"].get_string().value() == "computer_screenshot");
    assert(item["output"]["image_url"].get_string().value() == "data:image/png;base64,AA==");
    assert(item["output"]["detail"].get_string().value() == "original");
    assert(exchange.begin(next));
    assert(!exchange.finish(2, change(R"("r")", R"("r2")")));
    next.request++;
    assert(exchange.begin(next));
    assert(!exchange.finish(3, change(R"("call")", R"("call2")")));

    Exchange screen;
    assert(screen.begin(basis));
    auto shot = change(R"("click","button":"left","x":99,"y":0)", R"("screenshot")");
    auto event = R"({"type":"response.completed","response":)" + shot + "}";
    assert(std::holds_alternative<ObserveAgain>(assess(basis, screen.finish(1, event).value())));
    screen.cancel();
    assert(!screen.feedback(fresh));

    for (auto checks : {"null", "false", "[{}]", "[]", R"([{"id":"s"}])"}) {
        Exchange session;
        assert(session.begin(basis));
        auto review = session.finish(1, change("[]", checks)).value().review;
        assert(review == (checks == "[]"sv ? Review::clear :
                          checks[0] == '[' ? Review::pending : Review::unknown));
    }
    denied(change(R"("pending_safety_checks":[],)", ""));
    denied(change("[]", "[{}]"));
    denied(change("completed", "failed"));
    denied(change(R"("completed","call_id")", R"("incomplete","call_id")"));
    denied(change("null", "{}"));
    denied(change("99", R"(1,"\u0078":3)"));
    denied(change(R"("actions")", R"("modifiers":[],"actions")"));
    denied(change(R"("output":[)", R"("output":[{"type":"computer_call"},)"));
    denied(change("left", "right"));
    denied(change("click", "wait"));
    denied(change("99", R"(1,"keys":["Shift"])"));
    denied(change("99", R"(1,"scale":2)"));
    denied(change("99", R"(1},{"type":"screenshot","x":2)"));
    denied(change(R"("output":[)", R"("output":[{"type":"message"},)"));
    denied(change(R"("actions")", R"("action":{},"actions")"));
    denied(change(R"("call")", R"("")"));
    denied(sample + "{}");
    denied(R"({"type":"response.in_progress","response":)" + sample + "}");
    for (auto n : {"-1", "100", "1.0", "1e0", "4294967297", "18446744073709551616", "true"})
        denied(change("99", n));

    for (auto altered : {GeneratedFrame{basis, "AA==", true},
                         GeneratedFrame{fresh.source, "AA==", false},
                         GeneratedFrame{fresh.source, "AB==", true},
                         GeneratedFrame{fresh.source, "x\"==", true},
                         GeneratedFrame{{1, 2, 4, 5, 100, 50}, "AA==", true}}) {
        Exchange session;
        assert(session.begin(basis));
        assert(session.finish(1, sample));
        assert(!session.feedback(altered));
        assert(!session.feedback(fresh));
    }
}
