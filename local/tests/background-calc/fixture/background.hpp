#pragma once
#include "../../../../components/calc/calc.hpp"

namespace mako::calc::background {
enum class Ownership { unsupported, exclusiveGenerated };
struct Instance {
    Ownership ownership;
    int pid;
    std::string pipe, path;
};
enum class Stage { emptyDesktop, loaded, beforeEdit, beforeStore, afterStore };
using Guard = std::function<bool(const Instance&, Stage)>;

// A deliberately small fixture format. No arbitrary input document or expression.
std::string generated(int initial);
struct Values {
    int input, doubled;
    bool dirty;
    bool operator==(const Values&) const = default;
};

class Job final {
    struct Impl;
    std::unique_ptr<Impl> impl;
public:
    Job(const Instance&, int initial, Guard);
    ~Job();
    Values read() const;
    // Unknown includes an uncertain edit even when store was never reached.
    Receipt replaceOnce(int value) noexcept;
    // A refusal cannot overwrite the outcome of an earlier dispatch.
    std::optional<Receipt> outcome() const noexcept;
    // Requires another empty instance and the same bytes as just stored.
    Values reopen(const Instance&, Guard);
};
}
