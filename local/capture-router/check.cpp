#include "capture.hpp"
#include <array>
#include <cassert>
#include <limits>

#ifdef NDEBUG
#error Assertions required
#endif

using namespace md::graphics;
using namespace md::graphics::routing;

int main() {
    Size size{33, 33};
    std::vector<uint8_t> a(140 * 32 + 132), b(135 * 32 + 132);
    a[132] = 99; // padding
    b.back() = 1;
    std::array<uint32_t, 5> out{9, 9, 9, 9, 9};
    auto cpu = [&] { return compare(size, {a, 140}, {b, 135}, out); };
    assert(cpu() == Result::cpu);
    const std::array<uint32_t, 5> expected{0, 0, 0, 1, 9};
    assert(out == expected);
    for (auto stride : {size_t(131), std::numeric_limits<size_t>::max()})
        assert(compare(size, {a, stride}, {b, 135}, out) == Result::invalid);
    assert(compare(size, {a, 140}, {std::span(b).first(b.size()-1), 135}, out) == Result::invalid);
    assert(out == expected);

    unsigned calls = 0;
    auto fail = [&] {
        ++calls;
        out[0] = 99;
        return Result::invalid;
    };
    Router r(size);
    Cost cost{Storage::host, 0, 8712};
    assert(r.compare(cost, std::span(out).first(3), true, cpu, fail) == Result::invalid);
    assert(r.compare(cost, out, true, cpu, fail) == Result::cpu);
    assert(r.compare(cost, out, true, cpu, fail) == Result::fallback && out == expected);
    for (int i = 0; i < 65; ++i)
        assert(r.compare(cost, out, true, cpu, fail) == Result::cpu);
    assert(calls == 1);

    // Same frame size, different readback vs upload costs. A simulated
    // accelerator computes the full map from the originals.
    Size big{1024, 1024};
    std::vector<uint32_t> words(big.tiles());
    auto host = [&] { return Result::cpu; };
    auto device = [&] { return Result::accelerated; };
    Router cold(big);
    assert(cold.compare({Storage::host, 0, 8388608}, words, true, host, device) == Result::cpu);
    assert(cold.compare({Storage::device, 8388608, 4096}, words, true, host, device)
           == Result::accelerated);
    std::fill(words.begin(), words.end(), 1);
    assert(cold.compare({Storage::shared, 0, 0}, words, true, host, device) == Result::accelerated);
    assert(cold.compare({Storage::shared, 0, 0}, words, true, host, device) == Result::cpu);

    unsigned reads = 0;
    std::stop_source cancel;
    auto stream = wrap(size, [&](Request req, Map m, std::stop_token) -> Reading {
        ++reads;
        std::fill(m.begin(), m.end(), 1);
        if (reads == 1) return {State::pending};
        if (reads == 2) return {State::initial, Result::invalid, 4};
        assert(req.after == reads + 1);
        if (reads == 4) cancel.request_stop();
        return {State::compared, Result::cpu, reads + 2};
    });
    std::stop_source pre;
    pre.request_stop();
    assert(stream->read({}, out, pre.get_token()).state == State::cancelled);
    assert(stream->read({}, {}).state == State::invalid && !reads);
    assert(stream->read({}, out).state == State::pending && out == expected);
    assert(stream->read({}, out).state == State::initial && out == expected);
    assert(stream->read({}, out).state == State::compared && out[0] == 1 && out[4] == 9);
    out = expected;
    assert(stream->read({}, out, cancel.get_token()).state == State::cancelled && out == expected);
    assert(stream->read({}, out).state == State::cancelled && reads == 4);
    auto stale = wrap(size, [](Request, Map, std::stop_token) -> Reading {
        return {State::initial, Result::invalid, 42};
    });
    assert(stale->read({42}, out).state == State::stale);
    assert(stale->read({}, out).state == State::stale && out == expected);
}
