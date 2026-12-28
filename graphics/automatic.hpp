#pragma once
#include "diff.hpp"
#include <stop_token>
#include <vector>

namespace md::graphics {

// Keep one Automatic per stream. Constructing it never initializes a GPU.
//
//   md::graphics::Automatic frames;
//   std::vector<std::uint32_t> map(size.tiles());
//   auto result = frames.compare(size, before, after, map);
//
// Supply two stable packed BGRA8 spans of exactly width * height * 4 bytes.
// They may overlap each other, but not the output. Every non-invalid result
// publishes size.tiles() words. Invalid input leaves output and history alone.
// Serialize calls on a worker. Only a stop request may race a comparison.
// Cancellation is terminal. A request observed before publication discards
// the map. An in-flight GPU command can still block until it completes.
class Automatic {
public:
    Automatic() noexcept;
    ~Automatic();
    Automatic(const Automatic&) = delete;
    Automatic& operator=(const Automatic&) = delete;

    using Pixels = std::span<const std::uint8_t>;
    Result compare(Size, Pixels before, Pixels after, Map, std::stop_token = {});
    void cancel() noexcept;

private:
    struct Route;
    std::unique_ptr<Route> route_;
    std::vector<std::uint32_t> scratch_;
    [[maybe_unused]] bool retired_ = false;
    bool cancelled_ = false;
};

} // namespace md::graphics
