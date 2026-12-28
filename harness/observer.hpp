#pragma once
#include <simdjson.h>
#include <atomic>
#include <functional>
#include <optional>
#include <ostream>
#include <set>
#include <string>
#include <string_view>
#include <utility>

namespace koku::harness {
namespace detail {
using Value = simdjson::dom::element;

inline bool unique_keys(Value v) {
    if (v.is_object()) {
        std::set<std::string_view> keys;
        auto object = v.get_object().value();
        for (auto field : object)
            if (!keys.insert(field.key).second || !unique_keys(field.value)) return false;
    } else if (v.is_array()) {
        auto array = v.get_array().value();
        for (Value item : array) if (!unique_keys(item)) return false;
    }
    return true;
}
}

// One host-owned grant. Only revoke may race the serial reader.
// Join the reader before releasing the callback's dependencies.
class Observer final {
public:
    using Read = std::function<std::string(std::size_t)>;
    static constexpr std::size_t limit = 65536;

    explicit Observer(Read read) : read_(std::move(read)) {
        if (parser_.allocate(limit, 32)) throw std::bad_alloc();
    }
    Observer(const Observer&) = delete;
    Observer& operator=(const Observer&) = delete;

    void revoke() noexcept { revoked_.store(true); }

    std::optional<std::string> observe() noexcept {
        if (revoked_.load() || busy_) return {};
        busy_ = true;
        try {
            auto tree = read_(limit);
            if (valid(tree) && !revoked_.load()) {
                busy_ = false;
                return tree;
            }
        } catch (...) {
            // Never pass host diagnostics to the caller or retry an uncertain read.
        }
        revoke();
        busy_ = false;
        return {};
    }

private:
    bool valid(const std::string& tree) {
        detail::Value root;
        if (tree.size() > limit || parser_.parse(tree).get(root) ||
            !root.is_array() || !detail::unique_keys(root)) return false;
        auto nodes = root.get_array().value();
        for (detail::Value node : nodes) {
            auto value = node["value"];
            if (!node["role"].is_string() || !node["name"].is_string() ||
                (!value.error() && !value.is_string())) return false;
        }
        return true;
    }

    Read read_;
    simdjson::dom::parser parser_;
    std::atomic<bool> revoked_{false};
    bool busy_ = false;
};

inline int once(Observer& observer, std::ostream& out) {
    auto tree = observer.observe();
    if (!tree) return 1;
    out << *tree << '\n' << std::flush;
    return out ? 0 : 1;
}
}
