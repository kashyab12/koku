#pragma once

#include <cstddef>
#include <functional>
#include <string>
#include <vector>
#include <nlohmann/json.hpp>

namespace koku::browser {

// POST once relative to one fresh WebDriver session. Throw on transport
// failure. Return the HTTP status and complete W3C response body.
struct Response {
    int status;
    std::string body;
};
using Post = std::function<Response(const std::string&, const std::string&)>;

struct State {
    std::size_t focused;
    std::vector<std::string> values;
    bool modal;
    // Optional unique CSS witness, e.g. the last row of a virtual list.
    std::string witness;
};

enum class Result { verified, refused, unknown };

class Form final {
public:
    Form(Post post, std::string url, std::vector<std::string> inputs, std::string dialog);
    Form(const Form&) = delete;
    Form& operator=(const Form&) = delete;

    // One bind, then one key per call. Any failure retires the object.
    Result bind(const State&);
    Result key(const std::string& text, const State& after);

private:
    using Json = nlohmann::json;
    Json call(const std::string&, const Json&);
    bool valid(const State&) const;
    bool matches(const State&, bool binding);

    Post post_;
    std::string url_;
    std::vector<std::string> inputs_;
    std::string dialog_;
    Json pinned_;
    State current_{};
    enum class Phase { fresh, ready, stopped } phase_ = Phase::fresh;
};

} // namespace koku::browser
