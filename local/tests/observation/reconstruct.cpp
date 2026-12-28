#ifdef NDEBUG
#error Run reconstruction tests with assertions enabled
#endif
#include "observation.hpp"
#include <algorithm>
#include <cassert>
#include <iostream>
#include <random>

using namespace native_cu;
using namespace native_cu::observation;

constexpr Binding target{1, 7};

Reply frame(uint32_t id, uint32_t w = 33, uint32_t h = 35) {
    return {id, MD_OK, 0, 0, 1, w*h*4, w, h, Bytes(w*h*4)};
}

struct Sink {
    Bytes image;
    std::optional<Stamp> installed;
    unsigned full = 0, deltas = 0;
    std::size_t written = 0;

    bool operator()(const Update& u) {
        if (u.base) {
            assert(u.base == installed);
            ++deltas;
        } else {
            image.assign(u.bgra.size(), 0xcd);
            ++full;
        }
        written = 0;
        u.rows([&](unsigned x, unsigned y, auto bytes) {
            assert(y < u.current.height && x + bytes.size()/4 <= u.current.width);
            std::copy(bytes.begin(), bytes.end(), image.begin() + (y*u.current.width+x)*4);
            written += bytes.size();
        });
        assert(std::equal(image.begin(), image.end(), u.bgra.begin(), u.bgra.end()));
        installed = u.current;
        return true;
    }
};

int main() {
    using enum Outcome;
    Observer observer(target, 65536);
    Sink sink;
    auto r = frame(1);
    auto send = [&](std::optional<ChangeMap> map = {}, Trust trust = Trust::verify) {
        return observer.offer(target, r, sink.installed, sink, map, trust);
    };
    assert(send() == accepted && sink.full == 1);
    assert(send() == stale);
    r.id = 3;
    r.generation = 2;
    r.data.front() = 1;
    assert(observer.offer(target, r, sink.installed, [](auto&) { return false; }) == dropped);
    assert(send() == stale);
    r.id = 4;
    r.generation = 1;
    assert(send() == stale);
    r.generation = 2;
    try {
        observer.offer(target, r, sink.installed, [](auto&) -> bool { throw 1; });
        assert(false);
    } catch (int) {}
    assert(observer.baseline() == sink.installed && send() == stale);
    r.id = 5;
    r.status = MD_CANCELLED;
    assert(send() == invalid);
    r.status = MD_OK;
    r.id = 6;
    for (auto other : {Binding{2,7}, Binding{1,8}})
        assert(observer.offer(other, r, sink.installed, sink) == invalid);
    r.data.back() = 42;
    assert(send() == accepted && sink.written == 4096 + 12);
    ++r.id;
    assert(send() == accepted && sink.written == 0);

    r.data.back() = 43;
    uint32_t bits[]{0,0,0,1};
    auto tagged = [&] {
        ++r.id;
        return ChangeMap{*sink.installed, {target,r.id,r.generation,33,35}, bits};
    };
    auto wrong = tagged();
    ++wrong.before.id;
    assert(send(wrong, Trust::trusted_exact) == invalid);
    wrong = tagged();
    ++wrong.after.binding.scope;
    assert(send(wrong) == invalid);
    wrong = tagged();
    wrong.bits = wrong.bits.first(3);
    assert(send(wrong, Trust::trusted_exact) == invalid);
    bits[3] = 2;
    assert(send(tagged(), Trust::trusted_exact) == invalid);
    bits[3] = 0;
    assert(send(tagged()) == invalid);
    bits[3] = 1;
    assert(send(tagged()) == accepted && sink.written == 12);
    r.data.back() = 44;
    assert(send(tagged(), Trust::trusted_exact) == accepted && sink.written == 12);

    r = frame(20,35,33);
    r.generation = 2;
    assert(send() == accepted && sink.full == 2);
    ++r.id;
    sink.installed.reset();
    assert(send() == accepted && sink.full == 3);
    r = frame(22,129,128);
    r.generation = 2;
    assert(send() == over_budget && observer.baseline() == sink.installed);
    r.width = UINT32_MAX;
    assert(send() == invalid);
    r.width = 129;
    r.data.pop_back();
    assert(send() == invalid);
    std::mt19937 rng(17);
    for (unsigned i = 0; i < 2000; ++i) {
        if (i % 53 == 0) r = frame(23+i,1+rng()%128,1+rng()%128);
        r.id = 23+i;
        r.generation = 3+i/11;
        r.data[rng()%r.used] ^= 0xff;
        if (i%7 == 0) continue;
        if (i%13 == 0) {
            assert(observer.offer(target, r, sink.installed, [](auto&) { return false; }) == dropped);
        } else {
            assert(send() == accepted);
        }
        assert(observer.baseline() == sink.installed && observer.retained_bytes() == 65536);
    }
    std::cout << sink.full << " full, " << sink.deltas << " incremental reconstructions\n";
}
