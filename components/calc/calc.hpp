#pragma once
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace mako::calc {
struct Region {
    int columns, rows; // Top left rectangle on every sheet.
    bool operator==(const Region&) const = default;
};
struct Identity {
    std::string url, title, xid, uid;
    bool operator==(const Identity&) const = default;
};
enum class Kind { empty, text, number, formula };
struct Cell {
    Kind kind;
    std::string display, formula;
    std::optional<double> number;
    bool operator==(const Cell&) const = default;
};
struct Sheet {
    std::string name;
    std::vector<Cell> cells; // Row major.
    bool operator==(const Sheet&) const = default;
};
struct Book {
    Identity identity;
    Region region;
    std::vector<Sheet> sheets;
    int active;
    std::string selection;
    bool dirty;
    bool operator==(const Book&) const = default;
};
struct Editor {
    std::string documentPath, gridPath;
    std::optional<std::string> pending;
    bool operator==(const Editor&) const = default;
};
struct Observation {
    Book committed;
    Editor editor;
    bool operator==(const Observation&) const = default;
private:
    friend class Session;
    std::shared_ptr<const int> origin;
};

// Caller initializes AT-SPI and owns the desktop and pipe. Throws on disagreement.
Editor gtkEditor(const Book&, int pid, const std::string& windowPath);
struct Window { int pid; std::string path; };
using Guard = std::function<bool(const Identity&)>;
enum class Receipt { refused, unknown, stored };
class Session final {
    struct Impl;
    std::unique_ptr<Impl> impl;
public:
    Session(const std::string& privatePipe, Region, Window);
    ~Session();
    Identity identity() const;
    Book read() const;
    Observation observe() const;
    // Serialized use only. Guard confirms independent ownership and file checks.
    // One dispatch per session. A missing reply must be treated as unknown.
    Receipt storeOnce(const Observation& approved, const Guard&) noexcept;
};
}
