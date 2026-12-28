#pragma once

#include "proposal.hpp"

#include <simdjson.h>
#include <algorithm>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <utility>

namespace mako::inference::responses {

struct GeneratedFrame {
    Observation source;
    std::string_view png_base64;
    bool approved_for_feedback = false;
};

namespace detail {
using simdjson::dom::element;

// Reject ambiguous keys before looking up any field, including escaped aliases.
inline bool unique_keys(element value, unsigned depth = 0) {
    if (depth > 32)
        return false;
    if (value.is_object()) {
        std::set<std::string_view> keys;
        auto object = value.get_object().value();
        for (auto [key, child] : object)
            if (!keys.insert(key).second || !unique_keys(child, depth + 1))
                return false;
    } else if (value.is_array()) {
        auto array = value.get_array().value();
        for (auto child : array)
            if (!unique_keys(child, depth + 1))
                return false;
    }
    return true;
}

inline bool identifier(std::string_view id) {
    return !id.empty() && id.size() <= 256 &&
           std::all_of(id.begin(), id.end(), [](unsigned char c) { return c > 32 && c < 127; });
}

inline Proposal translate(element action) {
    auto fields = action.get_object().value();
    auto type = action["type"].get_string().value();
    if (type == "screenshot" && fields.size() == 1)
        return ObserveAgain{};
    if (type != "click" || action["button"].get_string().value() != "left")
        return {};
    auto keys = action["keys"];
    if (keys.error() == simdjson::NO_SUCH_FIELD) {
        if (fields.size() != 4)
            return {};
    } else if (fields.size() != 5 || keys.get_array().value().size() != 0) {
        return {};
    }
    auto x = action["x"].get_int64().value();
    auto y = action["y"].get_int64().value();
    if (!std::in_range<std::int32_t>(x) || !std::in_range<std::int32_t>(y))
        return {};
    return PrimaryClick{static_cast<std::int32_t>(x), static_cast<std::int32_t>(y)};
}

inline bool encoded(std::string_view data) {
    constexpr std::string_view alphabet =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    if (data.empty() || data.size() > 16 * 1024 * 1024 || data.size() % 4)
        return false;
    auto padding = data.ends_with("==") ? 2u : data.ends_with("=") ? 1u : 0u;
    data.remove_suffix(padding);
    return data.find_first_not_of(alphabet) == data.npos &&
           (alphabet.find(data.back()) & ((1u << (2 * padding)) - 1)) == 0;
}
} // namespace detail

// One serialized owner per bounded offline run. No I/O or execution authority.
class Exchange {
    std::uint64_t last_request{};
    std::optional<Observation> waiting;
    struct Pending {
        Observation basis;
        std::string call;
    };
    std::optional<Pending> pending;
    std::set<std::string> seen_calls, seen_responses;

public:
    Exchange() = default;
    Exchange(const Exchange&) = delete;
    Exchange& operator=(const Exchange&) = delete;

    [[nodiscard]] bool begin(Observation basis) {
        if (waiting || pending || basis.request <= last_request || !basis.target ||
            !basis.generation || !basis.frame || basis.width <= 0 || basis.height <= 0)
            return false;
        last_request = basis.request;
        waiting = basis;
        return true;
    }

    void cancel() {
        waiting.reset();
        pending.reset();
    }

    // Pass the trusted local request tag separately from the completed response JSON.
    // A matching terminal delivery retires the request even on a parse failure.
    [[nodiscard]] std::optional<Reply> finish(std::uint64_t request, std::string_view json) {
        if (!waiting || waiting->request != request)
            return {};
        Reply reply{*waiting};
        waiting.reset();
        if (json.size() > 1024 * 1024)
            return {};
        try {
            simdjson::dom::parser parser;
            auto root = parser.parse(json.data(), json.size()).value();
            if (!detail::unique_keys(root))
                return {};
            if (!root["type"].error()) {
                if (root["type"].get_string().value() != "response.completed")
                    return {};
                root = root["response"].value();
            }
            if (root["object"].get_string().value() != "response" ||
                root["status"].get_string().value() != "completed" ||
                !root["error"].is_null() || !root["incomplete_details"].is_null())
                return {};
            auto id = root["id"].get_string().value();
            if (!detail::identifier(id) || !seen_responses.emplace(id).second)
                return {};
            auto output = root["output"].get_array().value();
            if (output.size() != 1)
                return {};
            auto call = *output.begin();
            // Unknown call fields may change the meaning of an otherwise supported action.
            auto fields = call.get_object().value();
            for (auto field : fields) {
                auto key = field.key;
                if (key != "type" && key != "id" && key != "status" && key != "call_id" &&
                    key != "pending_safety_checks" && key != "actions" && key != "action")
                    return {};
            }
            if (call["type"].get_string().value() != "computer_call" ||
                call["status"].get_string().value() != "completed" ||
                !detail::identifier(call["id"].get_string().value()) ||
                (call["action"].error() != simdjson::NO_SUCH_FIELD && !call["action"].is_null()))
                return {};
            auto token = call["call_id"].get_string().value();
            if (!detail::identifier(token) || !seen_calls.emplace(token).second)
                return {};
            auto actions = call["actions"].get_array().value();
            if (actions.size() != 1)
                return {};
            reply.call = reply.response = Completion::complete;
            reply.calls = reply.actions = 1;
            auto checks = call["pending_safety_checks"];
            if (!checks.error() && checks.is_array())
                reply.review = checks.get_array().value().size() ? Review::pending : Review::clear;
            if (reply.review != Review::clear)
                return reply;
            reply.proposal = detail::translate(*actions.begin());
            if (!std::holds_alternative<Refusal>(assess(reply.basis, reply)))
                pending = Pending{reply.basis, std::string(token)};
            return reply;
        } catch (const simdjson::simdjson_error&) {
            return {};
        }
    }

    // The caller verifies effects and attests to the fresh image and its origin.
    [[nodiscard]] std::optional<std::string> feedback(GeneratedFrame frame) {
        if (!pending || frame.source.request != pending->basis.request)
            return {};
        auto link = std::move(*pending);
        pending.reset();
        auto expected = link.basis;
        if (frame.source.frame <= expected.frame)
            return {};
        expected.frame = frame.source.frame;
        if (expected != frame.source || !frame.approved_for_feedback ||
            !detail::encoded(frame.png_base64))
            return {};
        simdjson::builder::string_builder out;
        out.append_raw(R"({"type":"computer_call_output","call_id":)");
        out.escape_and_append_with_quotes(link.call);
        out.append_raw(R"(,"output":{"type":"computer_screenshot","detail":"original","image_url":"data:image/png;base64,)");
        out.append_raw(frame.png_base64);
        out.append_raw(R"("}})");
        std::string_view result;
        if (out.view().get(result))
            return {};
        return std::string(result);
    }
};

} // namespace mako::inference::responses
