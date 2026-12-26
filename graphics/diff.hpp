#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <span>

namespace md::graphics {

inline constexpr unsigned tile = 32;

struct Size {
    unsigned width, height;
    // Zero means empty or over budget.
    std::size_t tiles() const noexcept;
};

struct Frame {
    std::span<const std::uint8_t> bgra;
    std::size_t stride;
};

using Map = std::span<std::uint32_t>;
enum class Result { invalid, cpu, accelerated, fallback };

// Both frames have the same size. Output must be disjoint from the inputs.
// Invalid arguments leave the output untouched. Padding is never compared.
Result compare(Size, Frame before, Frame after, Map) noexcept;

// Optional fixed-size, single-owner workspace. Fill both packed BGRA8 spans
// before comparing. Spans remain valid through fallback, until destruction.
// A failed dispatch is retired and all subsequent compares run on the CPU.
class Workspace {
public:
    virtual ~Workspace() = default;
    virtual std::span<std::uint8_t> before() noexcept = 0;
    virtual std::span<std::uint8_t> after() noexcept = 0;
    virtual std::size_t buffer_bytes() const noexcept = 0;
    Result compare(Map) noexcept;

protected:
    explicit Workspace(Size size) noexcept : size_(size) {}
    Workspace(const Workspace&) = delete;
    Workspace& operator=(const Workspace&) = delete;

private:
    // Return only once the producer can safely reuse both spans.
    virtual bool dispatch(Map) noexcept = 0;
    const Size size_;
    bool retired_ = false;
};

// Link metal.mm only for a Metal build. Null means use compare() instead.
std::unique_ptr<Workspace> make_metal(Size) noexcept;

} // namespace md::graphics
