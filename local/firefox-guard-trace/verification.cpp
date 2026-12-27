// Link the unchanged worker RUN implementation to a scripted, input-free bridge.
#include <cassert>
#include <cstdlib>
static int words, probes, sends;
static uint64_t observed = 195;
uint32_t mw_word() { return ++words == 1 ? 1 : words == 2 ? MD_KEY : 0; }
uint64_t mw_long() { return 195; }
int32_t mw_string(uint32_t slot) { return slot < 2 ? -1 : 1; }
int32_t mw_complete() { return 1; }
int32_t mw_elapsed() { return 0; }
int32_t mw_wait(uint64_t, uint32_t) { return MD_OK; }
uint64_t mw_generation() { return observed; }
int32_t mw_probe(uint32_t slot) {
    ++probes;
    assert(slot == (probes == 1 ? 3 : 6));
    switch (probes) {
        case 1: return MD_OK;
        case 2: return MD_UNMET;
        case 3: ++observed; return MD_OK;
        case 4: return MD_STALE;
        default: std::abort();
    }
}
int32_t mw_validate() { return MD_OK; }
int32_t mw_send(uint64_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t) {
    ++sends;
    ++observed;
    return MD_OK;
}
int main() {
    Binding b{1, 195};
    Receipt receipt;
    assert(run_steps(b, receipt, {100}) == MD_UNKNOWN);
    assert(b.blocked && receipt.cause == MD_STALE && receipt.verified == 0);
    assert(sends == 1 && probes == 4);
    std::puts("match across change then stale blocked, one send");
}
