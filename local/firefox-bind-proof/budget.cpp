// Appended to the staged worker before main. No live bridge.
#include <cassert>

static int index_word, elapsed, open_time, wait_time, native_status, opened, waited, closed;
static bool revoked;
uint32_t mw_word() {
    constexpr uint32_t words[]{1, 1000, 0, 42, MD_ALLOW_FOREGROUND};
    assert(index_word < 5);
    return words[index_word++];
}
int32_t mw_elapsed() { return elapsed; }
int32_t mw_revoked() { return revoked; }
int32_t mw_string(uint32_t slot) { assert(!slot); return 1; }
int32_t mw_complete() { return 1; }
int32_t mw_open(uint32_t pid, uint32_t flags, uint64_t window, uint64_t birth, uint64_t lifetime) {
    assert(pid == 42 && flags == MD_ALLOW_FOREGROUND && !window && !birth && !lifetime);
    ++opened;
    elapsed = open_time;
    return native_status;
}
int32_t mw_wait(uint64_t after, uint32_t timeout) {
    assert(!after && !timeout);
    ++waited;
    elapsed = wait_time;
    return MD_OK;
}
uint64_t mw_generation() { return 3; }
void mw_close() { ++closed; }
uint64_t mw_long() { std::abort(); }
int32_t mw_read(uint32_t, uint32_t) { std::abort(); }
int32_t mw_probe(uint32_t) { std::abort(); }
int32_t mw_validate() { std::abort(); }
int32_t mw_send(uint64_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t) {
    std::abort();
}
static void check(int native, int at_open, int at_wait, int expected, int observations) {
    Binding b;
    Receipt r;
    native_status = native;
    open_time = at_open;
    wait_time = at_wait;
    index_word = elapsed = opened = waited = closed = 0;
    assert(execute(b, r, 9) == expected);
    assert(opened == !revoked && waited == observations && !r.verified);
    assert(closed == (!revoked && expected != MD_OK));
    assert(b.id == (expected == MD_OK ? 9u : 0u));
}
int main() {
    check(MD_OK, 999, 999, MD_OK, 1);
    check(MD_OK, 1000, 1000, MD_TIMEOUT, 0);
    check(MD_OK, 999, 1000, MD_TIMEOUT, 1);
    check(MD_UNMET, 55, 55, MD_UNMET, 0);
    check(MD_REFUSED, 1001, 1001, MD_TIMEOUT, 0);
    check(MD_OK, -1, -1, MD_CANCELLED, 0);
    revoked = true;
    check(MD_OK, 0, 0, MD_CANCELLED, 0);
    std::puts("Budget edges, masked refusal, first observation and cancellation passed");
}
