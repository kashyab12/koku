#include "../include/md_driver.h"
#include "bridge.h"
#include <array>
#include <span>
#ifdef __APPLE__
#include <cstdlib>
#include <string_view>
#endif

namespace {
enum class Command : uint32_t { open = 1, wait, tree, frame, probe, run, close, open_exact_v1 };

struct Binding {
    uint32_t id = 0;
    uint64_t latest = 0;
    bool blocked = false;
    bool exact_requested = false;
};

struct Receipt {
    int32_t cause = 0;
    uint32_t verified = 0;
};

struct Budget {
    int32_t limit;

    int32_t remaining() const {
        const auto elapsed = mw_elapsed();
        if (elapsed < 0) return MD_CANCELLED;
        if (limit == 0) return 0;
        return elapsed >= limit ? MD_TIMEOUT : limit - elapsed;
    }

    int32_t checked(int32_t result) const {
        const auto left = remaining();
        if (left < 0) return left;
        return result < MD_TIMEOUT || result > MD_OK ? MD_UNKNOWN : result;
    }
};

int32_t observe(Binding& b, uint64_t after, Budget budget) {
    const auto left = budget.remaining();
    if (left < 0) return left;
    const auto timeout = after == 0 ? 0u : static_cast<uint32_t>(left);
    const auto status = budget.checked(mw_wait(after, timeout));
    if (status != MD_OK) return status;
    const auto generation = mw_generation();
    if (generation <= after || generation < b.latest) {
        b.blocked = true;
        return MD_UNKNOWN;
    }
    b.latest = generation;
    return MD_OK;
}

bool condition(uint32_t slot) {
    const auto role = mw_string(slot);
    const auto name = mw_string(slot + 1);
    mw_string(slot + 2);
    return role > 0 && name >= 0;
}

struct Step {
    uint64_t generation;
    uint32_t op, slot, x, y, dx, dy;

    uint32_t pre() const { return slot + 3; }
    uint32_t post() const { return slot + 6; }

    bool parse_strings() const {
        const auto role = mw_string(slot);
        const auto name = mw_string(slot + 1);
        const auto value = mw_string(slot + 2);
        if (!condition(pre()) || !condition(post()) || generation == 0) return false;

        const bool point = x <= INT32_MAX && y <= INT32_MAX;
        const bool end = dx <= INT32_MAX && dy <= INT32_MAX;
        const bool origin = x == 0 && y == 0;
        const bool zero = dx == 0 && dy == 0;
        const bool unnamed = role < 0 && name < 0;
        switch (op) {
        case MD_PRESS: return origin && zero && role > 0 && name >= 0 && value < 0;
        case MD_SET: return origin && zero && role > 0 && name >= 0 && value >= 0;
        case MD_CLICK:
        case MD_MOVE: return point && zero && unnamed && value < 0;
        case MD_DRAG: return point && end && unnamed && value < 0;
        // Scroll deltas are signed wire words and may have the high bit set.
        case MD_SCROLL: return point && !zero && unnamed && value < 0;
        case MD_KEY:
        case MD_TEXT: return origin && zero && unnamed && value > 0;
        default: return false;
        }
    }
};

int32_t verify(Binding& b, uint32_t slot, Budget budget) {
    const auto first = observe(b, 0, budget);
    if (first != MD_OK) return first;
    for (;;) {
        const auto before = b.latest;
        const auto post = budget.checked(mw_probe(slot));
        if (post < 0) return post;
        // Wait only for an unmet condition. A match must still be current
        // before we let the next step inherit this observation.
        const auto status = observe(b, post == MD_OK ? 0 : before, budget);
        if (status != MD_OK) return status;
        if (post == MD_OK && b.latest == before) return MD_OK;
    }
}

int32_t run_steps(Binding& b, Receipt& receipt, Budget budget) {
    std::array<Step, MW_MAX_STEPS> storage;
    const auto count = mw_word();
    if (count == 0 || count > storage.size()) return MD_REFUSED;
    const auto steps = std::span{storage}.first(count);
    uint32_t slot = 0;
    for (auto& s : steps) {
        // Braced initialization sequences the reads in wire order.
        s = {mw_long(), mw_word(), slot, mw_word(), mw_word(), mw_word(), mw_word()};
        if (!s.parse_strings()) return MD_REFUSED;
        slot += MW_STEP_STRINGS;
    }
    if (mw_complete() != 1 || b.blocked) return MD_REFUSED;

#ifdef __APPLE__
    // Indexed AX probes cannot detect every silent sibling rename. RUN
    // needs fresh uniqueness for both preconditions and postconditions.
    const char* indexed = std::getenv("MD_AX_INCREMENTAL");
    if (indexed && std::string_view(indexed) == "1") return MD_UNSUPPORTED;
#endif
    for (const auto& s : steps) {
        if (b.latest != s.generation) return MD_STALE;
        const auto status = observe(b, 0, budget);
        if (status != MD_OK) return status;
        if (b.latest != s.generation) return MD_STALE;
        const auto pre = budget.checked(mw_probe(s.pre()));
        if (pre != MD_OK) return pre;
        const auto post = budget.checked(mw_probe(s.post()));
        if (post == MD_OK) return MD_REFUSED;
        if (post != MD_UNMET) return post;
        // The probes may have taken time. Recheck authority before the
        // last deadline check and before entering the dispatch path.
        const auto identity = mw_validate();
        if (identity != MD_OK) return identity;
        const auto left = budget.remaining();
        if (left < 0) return left;

        const auto sent = mw_send(s.generation, s.op, s.slot, s.x, s.y, s.dx, s.dy);
        if (sent == MD_REFUSED || sent == MD_STALE || sent == MD_UNSUPPORTED) return sent;
        const auto result = sent == MD_OK ? verify(b, s.post(), budget) : sent;
        if (result != MD_OK) {
            b.blocked = true;
            receipt.cause = result;
            return MD_UNKNOWN;
        }
        ++receipt.verified;
    }
    return MD_OK;
}

int32_t execute(Binding& b, Receipt& receipt, uint32_t id) {
    const auto command = static_cast<Command>(mw_word());
    // Even a malformed exact bind must never become a PID/title bind.
    if (!b.id && command == Command::open_exact_v1) b.exact_requested = true;
    if (command == Command::open && b.exact_requested) return MD_CANCELLED;
    const auto millis = mw_word();
    const auto binding = mw_word();
    if (binding != b.id || millis > 60000 || (millis == 0 && command != Command::wait))
        return MD_REFUSED;
    const Budget budget{static_cast<int32_t>(millis)};
    if (command != Command::close && mw_revoked()) return MD_CANCELLED;
    const bool exact = command == Command::open_exact_v1;
    if (command == Command::open || exact) {
        const auto pid = mw_word();
        const auto flags = mw_word();
        if (binding || !pid || pid > INT32_MAX || flags > MD_ALLOW_FOREGROUND)
            return MD_REFUSED;
        const auto window = exact ? mw_long() : 0;
        const auto birth = exact ? mw_long() : 0;
        const auto lifetime = exact ? mw_long() : 0;
        if (exact && (flags || !window || !birth || !lifetime)) return MD_REFUSED;
        if (mw_string(0) <= 0 || mw_complete() != 1) return MD_REFUSED;
        const auto left = budget.remaining();
        if (left < 0) return left;
        const auto opened = budget.checked(mw_open(pid, flags, window, birth, lifetime));
        const auto first = opened == MD_OK ? observe(b, 0, budget) : opened;
        if (first == MD_OK) b.id = id;
        else mw_close();
        return first;
    }
    if (!b.id) return MD_REFUSED;
    switch (command) {
    case Command::wait: {
        const auto after = mw_long();
        if (mw_complete() != 1) return MD_REFUSED;
        return observe(b, after, budget);
    }
    case Command::tree:
    case Command::frame:
    case Command::probe: {
        uint32_t cap = 0;
        if (command == Command::probe) {
            if (!condition(0)) return MD_REFUSED;
        } else {
            cap = mw_word();
            if (cap > 67108864 || (command == Command::tree && cap > 4194304))
                return MD_REFUSED;
        }
        if (mw_complete() != 1) return MD_REFUSED;
        const auto before = observe(b, 0, budget);
        if (before != MD_OK) return before;
        const auto generation = b.latest;
        const auto result = budget.checked(command == Command::probe
            ? mw_probe(0) : mw_read(command == Command::frame, cap));
        if (result < 0) return result;
        const auto after = observe(b, 0, budget);
        if (after != MD_OK) return after;
        return generation == b.latest ? result : MD_STALE;
    }
    case Command::run: return run_steps(b, receipt, budget);
    case Command::close:
        if (mw_complete() != 1) return MD_REFUSED;
        mw_close();
        b = {};
        return MD_OK;
    default: return MD_REFUSED;
    }
}
} // namespace

int main() {
    if (mw_start() != 1) return 0;
    Binding binding;
    uint32_t high = 0;
    while (const auto id = mw_next()) {
        Receipt receipt;
        int32_t status = MD_REFUSED;
        if (id > high) {
            high = id;
            status = execute(binding, receipt, id);
        }
        mw_reply(status, receipt.cause, binding.latest, receipt.verified);
    }
    mw_close();
}
