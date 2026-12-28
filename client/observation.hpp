#pragma once

#include "client.hpp"
#include "../graphics/diff.hpp"
#include <cstring>
#include <memory>
#include <utility>

namespace native_cu::observation {

struct Binding {
    uint64_t scope, identity; // Caller-issued, unique per open and target.
    bool operator==(const Binding&) const = default;
};

struct Stamp {
    Binding binding;
    uint32_t id;
    uint64_t generation;
    uint32_t width, height;
    bool operator==(const Stamp&) const = default;
};

using Bits = std::span<const uint32_t>;
struct ChangeMap {
    Stamp before, after;
    Bits bits;
};

enum class Trust { verify, trusted_exact };
enum class Outcome { invalid, stale, over_budget, dropped, accepted };

// All spans expire on callback return. No base means replace the entire image.
// Otherwise bits are in graphics::compare order, including clipped edge tiles.
struct Update {
    Stamp current;
    std::optional<Stamp> base;
    std::span<const uint8_t> bgra;
    Bits bits;

    // Each row is packed BGRA starting at (x,y), without unchanged tiles.
    template<class Visit>
    void rows(Visit&& visit) const {
        constexpr auto step = md::graphics::tile;
        const auto [binding, id, generation, width, height] = current;
        if (!base) {
            for (unsigned y = 0; y < height; ++y)
                visit(0u, y, bgra.subspan(y * width * 4, width * 4));
            return;
        }
        std::size_t index = 0;
        for (unsigned y = 0; y < height; y += step)
            for (unsigned x = 0; x < width; x += step) {
                if (!bits[index++]) continue;
                const unsigned count = width - x < step ? width - x : step;
                for (unsigned row = y; row < height && row < y + step; ++row)
                    visit(x, row, bgra.subspan((row * width + x) * 4, count * 4));
            }
    }
};

// Single owner, synchronous, non-reentrant. Keep one per binding. The byte
// limit covers retained pixel storage. Comparison scratch dies on return.
class Observer {
    const Binding binding_;
    const std::size_t limit_;
    std::unique_ptr<uint8_t[]> pixels_;
    std::optional<Stamp> base_;
    uint32_t seen_ = 0;
    uint64_t generation_ = 0;

public:
    explicit Observer(Binding binding, std::size_t limit)
        : binding_(binding), limit_(limit) {
        if (!binding.scope || !binding.identity || !limit || limit > 32u * 1024 * 1024)
            throw std::invalid_argument("Invalid observation binding or pixel budget");
        pixels_ = std::make_unique_for_overwrite<uint8_t[]>(limit);
    }
    Observer(const Observer&) = delete;
    Observer& operator=(const Observer&) = delete;

    std::size_t retained_bytes() const noexcept { return limit_; }
    std::optional<Stamp> baseline() const noexcept { return base_; }

    // Return true from consume only after installing the entire update.
    // A rejection or exception consumes the id but preserves the old pixels.
    template<class Consume>
    Outcome offer(Binding source, const Reply& r, std::optional<Stamp> installed,
                  Consume&& consume, std::optional<ChangeMap> supplied = {},
                  Trust trust = Trust::verify) {
        using namespace md::graphics;
        const Size size{r.width, r.height};
        const auto count = size.tiles();
        if (source != binding_ || !r.id || !r.generation || r.status != MD_OK ||
            r.verified || r.cause || !count || r.used != r.width * r.height * 4 ||
            r.used != r.data.size())
            return Outcome::invalid;
        if (r.id <= seen_ || r.generation < generation_) return Outcome::stale;
        seen_ = r.id;
        generation_ = r.generation;
        if (r.used > limit_) return Outcome::over_budget;

        const Stamp next{source, r.id, r.generation, r.width, r.height};
        Update update{next, {}, r.data, {}};
        std::vector<uint32_t> cpu;
        if (base_ && installed == base_ && base_->width == r.width &&
            base_->height == r.height) {
            update.base = base_;
            if (supplied && (supplied->before != *base_ || supplied->after != next ||
                             supplied->bits.size() != count))
                return Outcome::invalid;
            if (supplied && trust == Trust::trusted_exact) {
                // Only for a trusted producer comparing these exact two
                // immutable images. Shape checks cannot detect missing bits.
                for (auto bit : supplied->bits)
                    if (bit > 1) return Outcome::invalid;
                update.bits = supplied->bits;
            } else {
                cpu.resize(count);
                const std::size_t stride = r.width * 4;
                if (compare(size, {{pixels_.get(), r.used}, stride}, {r.data, stride}, cpu)
                    != Result::cpu)
                    return Outcome::invalid;
                if (supplied && std::memcmp(cpu.data(), supplied->bits.data(),
                                            count * sizeof(uint32_t)))
                    return Outcome::invalid;
                update.bits = cpu;
            }
        } else if (supplied) {
            return Outcome::invalid;
        }

        if (!consume(std::as_const(update))) return Outcome::dropped;
        std::memcpy(pixels_.get(), r.data.data(), r.used);
        base_ = next;
        return Outcome::accepted;
    }
};

} // namespace native_cu::observation
