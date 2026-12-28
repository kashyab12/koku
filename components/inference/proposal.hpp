#pragma once

#include <cstdint>
#include <variant>

namespace mako::inference {

// Local references only. A new request must have a fresh, nonzero ID.
struct Observation {
    std::uint64_t request, target, generation, frame;
    std::int32_t width, height; // Original window image in pixels.
    bool operator==(const Observation&) const = default;
};

struct ObserveAgain {};
struct PrimaryClick {
    std::int32_t x, y;
};
using Proposal = std::variant<std::monostate, ObserveAgain, PrimaryClick>;

enum class Completion { unknown, complete };
enum class Review { unknown, pending, clear };

struct Reply {
    Observation basis{};
    Completion response{};
    Completion call{};
    Review review{};
    std::uint32_t calls{};
    std::uint32_t actions{};
    Proposal proposal{};
};

enum class Refusal { invalid_observation, stale, incomplete, review, ambiguous, unsupported, outside };
using Assessment = std::variant<Refusal, ObserveAgain, PrimaryClick>;

// Pure preflight. Even a matching proposal confers no authority to act.
[[nodiscard]] inline Assessment assess(const Observation& current, const Reply& reply) {
    if (!current.request || !current.target || !current.generation || !current.frame ||
        current.width <= 0 || current.height <= 0)
        return Refusal::invalid_observation;
    if (reply.basis != current)
        return Refusal::stale;
    if (reply.response != Completion::complete || reply.call != Completion::complete)
        return Refusal::incomplete;
    if (reply.review != Review::clear)
        return Refusal::review;
    if (reply.calls != 1 || reply.actions != 1)
        return Refusal::ambiguous;
    if (std::holds_alternative<ObserveAgain>(reply.proposal))
        return ObserveAgain{};
    const auto* click = std::get_if<PrimaryClick>(&reply.proposal);
    if (!click)
        return Refusal::unsupported;
    if (click->x < 0 || click->y < 0 || click->x >= current.width || click->y >= current.height)
        return Refusal::outside;
    return *click;
}

} // namespace mako::inference
