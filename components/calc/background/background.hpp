#pragma once
#include "../calc.hpp"

namespace mako::calc::background {
enum class Ownership { unsupported, exclusiveGenerated };
struct Instance {
    Ownership ownership;
    int pid;
    std::string pipe, path;
};
enum class Stage { emptyDesktop, loaded, beforeEdit, beforeStore, afterStore };
using Guard = std::function<bool(const Instance&, Stage)>;

struct Edit {
    std::string sheet;
    int column, row; // Zero based.
    int before, after;
    bool operator==(const Edit&) const = default;
};
struct Expected {
    int before, after;
    std::string formula; // Exact UNO readback only. Empty for numeric literals.
};
struct Plan {
    std::string original; // Independently retained bytes from the trusted generator.
    Edit edit;
    Region region;
    std::vector<Expected> cells; // Dense, row major, from the sheet origin.
};
struct Values {
    std::vector<int> numbers;
    bool dirty;
    bool operator==(const Values&) const = default;
};

class Job final {
    struct Impl;
    std::unique_ptr<Impl> impl;
public:
    Job(const Instance&, const Plan&, Guard);
    ~Job();
    Values read() const;
    // Unknown includes an uncertain edit even when store was never reached.
    Receipt replaceOnce(Edit) noexcept;
    std::optional<Receipt> outcome() const noexcept;
    Values reopen(const Instance&, Guard);
};
}
