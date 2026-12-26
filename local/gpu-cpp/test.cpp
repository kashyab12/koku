#include "diff.hpp"

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace md::graphics;

#define CHECK(condition) do { if (!(condition)) { \
    std::fprintf(stderr, "failed at line %d\n", __LINE__); std::abort(); \
} } while (false)

class Broken final : public Workspace {
    std::array<std::uint8_t, 132> a{}, b{};
public:
    unsigned attempts = 0;
    Broken() : Workspace({33, 1}) {}
    std::span<std::uint8_t> before() noexcept override { return a; }
    std::span<std::uint8_t> after() noexcept override { return b; }
    std::size_t buffer_bytes() const noexcept override { return sizeof a + sizeof b; }
    bool dispatch(Map out) noexcept override {
        ++attempts;
        out[0] = 99;
        return false;
    }
};

static void failures() {
    Broken backend;
    std::array<std::uint32_t, 3> out{7, 7, 7};
    Frame a{backend.before(), 132};
    for (Size bad : {Size{0, 1}, Size{1, 0}, Size{8193, 1}, Size{4096, 2160},
                     Size{~0u, ~0u}}) {
        CHECK(!bad.tiles());
        CHECK(compare(bad, a, a, out) == Result::invalid);
#ifdef TEST_METAL
        CHECK(!make_metal(bad));
#endif
    }
    CHECK(compare({33, 1}, a, {a.bgra, 131}, out) == Result::invalid);
    CHECK(compare({1, 2}, {a.bgra, SIZE_MAX}, a, out) == Result::invalid);
    CHECK(compare({1, 2}, a, a, out) == Result::invalid);
    CHECK(compare({1, 1}, {}, a, out) == Result::invalid);
    CHECK(compare({33, 1}, a, a, Map(out).first(1)) == Result::invalid);
    CHECK(backend.compare(Map(out).first(1)) == Result::invalid);
    CHECK(!backend.attempts && out[0] == 7 && out[1] == 7);
    backend.after().back() = 1;
    CHECK(backend.compare(out) == Result::fallback);
    CHECK(out[0] == 0 && out[1] == 1 && out[2] == 7);
    backend.after().back() = 0;
    backend.before()[0] = 1;
    CHECK(backend.compare(out) == Result::fallback);
    CHECK(out[0] == 1 && out[1] == 0 && backend.attempts == 1);
}

static void exercise(Size s) {
    unsigned row = s.width * 4, pa = row + 3, pb = row + 7;
    std::vector<std::uint8_t> a(pa * s.height - 3, 0xaa), b(pb * s.height - 7, 0xbb);
    std::vector<std::uint32_t> out(s.tiles() + 1, 42), expected(s.tiles() + 1);
    expected.back() = 42;
#ifdef TEST_METAL
    auto metal = make_metal(s);
    CHECK(metal);
    auto first = metal->before().data();
    auto bytes = metal->buffer_bytes();
    CHECK(bytes >= row * s.height * 2 + s.tiles() * 4);
#endif
    unsigned seed = 1;
    for (unsigned trial = 0; trial < 8; ++trial) {
        std::fill_n(expected.begin(), s.tiles(), 0);
        for (unsigned y = 0; y < s.height; ++y) {
            for (unsigned x = 0; x < row; ++x) {
                seed = seed * 1664525 + 1013904223;
                auto& left = a[y * pa + x];
                auto& right = b[y * pb + x];
                right = left = seed >> 24;
                if (trial == 1 || (trial == 2 && seed % 4093 == 0) ||
                    (trial >= 3 && trial <= 6 && y + 1 == s.height && x == row - (7 - trial)))
                    right ^= 128;
                if (right != left)
                    expected[y / 32 * ((s.width + 31) / 32) + x / 128] = 1;
            }
#ifdef TEST_METAL
            std::copy_n(a.data() + y * pa, row, metal->before().data() + y * row);
            std::copy_n(b.data() + y * pb, row, metal->after().data() + y * row);
#endif
        }
        CHECK(compare(s, {a, pa}, {b, pb}, out) == Result::cpu);
        CHECK(out == expected);
#ifdef TEST_METAL
        std::fill_n(out.begin(), s.tiles(), 42);
        CHECK(metal->compare(out) == Result::accelerated);
        CHECK(out == expected && first == metal->before().data() && bytes == metal->buffer_bytes());
#endif
    }
}

int main() {
    failures();
    for (Size size : {Size{1, 1}, Size{31, 33}, Size{32, 32}, Size{33, 31},
                      Size{65, 65}, Size{127, 97}, Size{8192, 1}, Size{1, 8192}})
        exercise(size);
    std::puts("tile comparisons passed");
}
