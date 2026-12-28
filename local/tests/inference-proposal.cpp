#include "../../components/inference/proposal.hpp"

#include <cstdlib>
#include <iostream>

using namespace mako::inference;

int main() {
    const Observation current{1, 2, 3, 4, 640, 480};
    const Reply valid{current, Completion::complete, Completion::complete,
                      Review::clear, 1, 1, PrimaryClick{639, 479}};
    int checks = 0;
    auto check = [&](bool ok) {
        if (!ok) {
            std::cerr << "Failed check " << checks + 1 << '\n';
            std::exit(EXIT_FAILURE);
        }
        ++checks;
    };
    auto rejects = [&](Observation now, Reply reply, Refusal expected) {
        auto result = assess(now, reply);
        auto reason = std::get_if<Refusal>(&result);
        check(reason && *reason == expected);
    };
    auto changed = [&](auto member, auto value) {
        auto reply = valid;
        reply.*member = value;
        return reply;
    };
    for (auto point : {PrimaryClick{0, 0}, PrimaryClick{639, 479}}) {
        auto result = assess(current, changed(&Reply::proposal, point));
        auto click = std::get_if<PrimaryClick>(&result);
        check(click && click->x == point.x && click->y == point.y);
    }
    check(std::holds_alternative<ObserveAgain>(
        assess(current, changed(&Reply::proposal, ObserveAgain{}))));
    for (auto point : {PrimaryClick{-1, 0}, PrimaryClick{0, -1},
                       PrimaryClick{640, 0}, PrimaryClick{0, 480}})
        rejects(current, changed(&Reply::proposal, point), Refusal::outside);
    for (auto field : {&Observation::request, &Observation::target,
                       &Observation::generation, &Observation::frame}) {
        auto now = current;
        ++(now.*field);
        rejects(now, valid, Refusal::stale);
        now.*field = 0;
        rejects(now, changed(&Reply::basis, now), Refusal::invalid_observation);
    }
    for (auto field : {&Observation::width, &Observation::height}) {
        auto now = current;
        --(now.*field);
        rejects(now, valid, Refusal::stale);
        for (int size : {0, -1}) {
            now.*field = size;
            rejects(now, changed(&Reply::basis, now), Refusal::invalid_observation);
        }
    }
    for (auto field : {&Reply::response, &Reply::call})
        rejects(current, changed(field, Completion::unknown), Refusal::incomplete);
    for (auto review : {Review::unknown, Review::pending})
        rejects(current, changed(&Reply::review, review), Refusal::review);
    for (auto field : {&Reply::calls, &Reply::actions})
        for (unsigned count : {0u, 2u})
            rejects(current, changed(field, count), Refusal::ambiguous);
    rejects(current, changed(&Reply::proposal, std::monostate{}), Refusal::unsupported);
    rejects(current, Reply{current}, Refusal::incomplete);
    std::cout << checks << " offline checks passed\n";
}
