#include "browser.hpp"

#include <stdexcept>

using namespace koku::browser;
using Json = nlohmann::json;
namespace {
void require(bool ok) {
    if (!ok) throw std::runtime_error("browser regression");
}
constexpr auto element = "element-6066-11e4-a52e-4f735466cecf";
const State initial{0, {"Z", "B", "memo"}, false, "li:first-child"};
const State last{0, {"A", "B", "memo"}, false, "li:last-child"};
const State edited{0, {"xA", "B", "memo"}, false, ""};
const State modal{2, {"xA", "B", "memo"}, true, ""};
const State note{2, {"xA", "B", "ymemo"}, true, ""};
const State done{0, {"xA", "B", "ymemo"}, false, ""};

struct Wire {
    Json refs = Json::array();
    int calls = 0;
    std::vector<std::string> keys;
    int fault = 0;
    Response bad{200, R"({"value":null})"};
    Wire() {
        for (auto name : {"root", "dialog", "order", "guard", "note"})
            refs.push_back(Json{{element, name}});
    }

    Response operator()(const std::string& path, const std::string& raw) {
        ++calls;
        auto body = Json::parse(raw);
        if (path != "/execute/sync")
            keys.push_back(path + ":" + body.at("text").get<std::string>());
        if (calls == fault) {
            if (!bad.status) throw std::runtime_error("lost response");
            return bad;
        }
        if (path != "/execute/sync") return {200, R"({"value":null})"};
        const auto& args = body.at("args");
        require(args.at(7) == (calls == 1 ? Json(nullptr) : refs));
        require(args.at(4).at(1) == "B");
        return {200, Json{{"value", refs}}.dump()};
    }

    Form form() {
        return Form(std::ref(*this), "file:///orders.html", {"#order", "#guard", "#note"}, "dialog");
    }
};

void failure(int fault, Response response) {
    Wire wire;
    wire.fault = fault;
    wire.bad = response;
    auto form = wire.form();
    if (fault == 1) require(form.bind(initial) == Result::refused);
    else {
        require(form.bind(initial) == Result::verified);
        require(form.key("\uE010", last) == (fault == 2 ? Result::refused : Result::unknown));
    }
    require(form.key("\uE010", last) == Result::refused);
    require(form.bind(initial) == Result::refused);
    require(wire.calls == fault && wire.keys.size() == (fault < 3 ? 0u : 1u));
}
} // namespace

int main() {
    Wire wire;
    auto form = wire.form();
    require(form.bind(initial) == Result::verified);
    require(form.key("\uE010", last) == Result::verified);
    require(form.key("x", edited) == Result::verified);
    require(form.key("\uE007", modal) == Result::verified);
    require(form.key("y", note) == Result::verified);
    require(form.key("\uE00C", done) == Result::verified);
    require(wire.keys == std::vector<std::string>{
        "/element/order/value:\uE010", "/element/order/value:x",
        "/element/order/value:\uE007", "/element/note/value:y", "/element/note/value:\uE00C"});
    require(wire.calls == 16);
    for (int i = 1; i <= 4; ++i) {
        failure(i, {0, ""});
        failure(i, {404, R"({"value":{"error":"stale element reference"}})"});
        failure(i, {200, "{"});
        failure(i, {200, "{}"});
        failure(i, {200, R"({"value":false})"});
        if (i != 3) failure(i, {200, R"({"value":null})"});
    }
    for (int i : {1, 2, 4}) {
        auto changed = wire.refs;
        changed[2][element] = i == 1 ? "../value" : "other";
        failure(i, {200, Json{{"value", changed}}.dump()});
    }
    auto dup = wire.refs;
    dup[3] = dup[2];
    failure(1, {200, Json{{"value", dup}}.dump()});
    for (auto key : {"", "xy", "\n", "\uE003"}) {
        Wire bad;
        auto f = bad.form();
        require(f.bind(initial) == Result::verified && f.key(key, last) == Result::refused);
        require(bad.calls == 1);
    }
    require(form.key("x", done) == Result::refused && wire.calls == 16);
}
