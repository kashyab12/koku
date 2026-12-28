#include "../native-cu-client/client.hpp"
#include <algorithm>
#include <iostream>
#include <type_traits>

using namespace native_cu;

struct Refuse {
    Bytes sent;
    void write(std::span<const uint8_t> b, Clock::time_point) {
        sent.assign(b.begin(), b.end());
    }
    void read(std::span<uint8_t> h, Clock::time_point) {
        std::fill(h.begin(), h.end(), 0);
        h[0] = sent.at(4);
        std::fill_n(h.begin()+4, 4, 255); // MD_REFUSED
    }
};

using C = Client<Refuse>;
using Bind = Reply (C::*)(uint32_t, const Text&);
static_assert(std::is_same_v<decltype(&C::bind), Bind>);
static_assert(std::is_same_v<decltype(&C::bindForeground), Bind>);
static_assert(MD_ALLOW_FOREGROUND == 1 && MD_REFUSED == -1);

int main() {
    Refuse io;
    C c(io);
    Bytes expected{26,0,0,0, 1,0,0,0, 1,0,0,0, 232,3,0,0, 0,0,0,0,
                   42,0,0,0, 0,0,0,0, 2,0,0,0, 'T',0};
    auto check = [&](Bind bind, uint8_t id, uint8_t flag) {
        expected[4] = id;
        expected[24] = flag;
        auto r = (c.*bind)(42, "T");
        if (io.sent != expected || r.status != MD_REFUSED || r.verified || c.stopped())
            throw std::runtime_error("OPEN or refusal mismatch");
    };
    check(&C::bind, 1, 0);
    check(&C::bindForeground, 2, 1);
    check(&C::bind, 3, 0);
    for (auto bind : {&C::bind, &C::bindForeground}) {
        try {
            (c.*bind)(42, std::string("T\0x",3));
            return 1;
        } catch (const std::invalid_argument&) {
            if (io.sent != expected) return 1;
        }
    }
    check(&C::bind, 4, 0);
    std::cout << "PASS OPEN bytes, refusal, no sticky flag, invalid titles\n";
}
