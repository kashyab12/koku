// Script the wait boundary. No adapter or desktop access.
#include <cassert>
#include <cstdint>
#include "../../include/md_driver.h"
struct Binding { uint64_t latest = 1; };
static int elapsed, events, delay, result;
static uint64_t generation;
static int mw_elapsed() { return elapsed; }
static uint64_t mw_generation() { return generation; }
static int mw_wait(uint64_t, int interval) {
    assert(interval == 800);
    if (events-- > 0) {
        ++generation;
        return MD_OK;
    }
    elapsed += delay;
    return result;
}
struct Budget {
    int limit;
    int remaining() const {
        return elapsed < 0 ? MD_CANCELLED : elapsed >= limit ? MD_TIMEOUT : limit - elapsed;
    }
    int checked(int status) const { return remaining() < 0 ? remaining() : status; }
};
#include "quiet.h"
int main() {
    auto check = [](int count, int ms, int status, int limit = 20000, uint64_t initial = 1) {
        Binding b;
        elapsed = 0;
        generation = initial;
        events = count;
        delay = ms;
        result = status;
        return settle(b, {limit});
    };
    assert(check(32, 800, MD_TIMEOUT) == MD_OK);
    assert(check(256, 800, MD_TIMEOUT) == MD_TIMEOUT);
    assert(check(0, 799, MD_TIMEOUT) == MD_TIMEOUT);
    assert(check(0, 805, MD_TIMEOUT, 804) == MD_TIMEOUT);
    assert(check(0, 800, MD_TIMEOUT, 800) == MD_TIMEOUT);
    assert(check(0, -1, MD_TIMEOUT) == MD_CANCELLED);
    assert(check(1, 0, MD_CANCELLED) == MD_CANCELLED);
    assert(check(1, 0, MD_STALE) == MD_STALE);
    assert(check(1, 800, MD_TIMEOUT, 20000, 0) == MD_UNKNOWN);
}
