// Link just run_steps against a deterministic bridge. No process or X input.
#include <cassert>

static int words, sends, probes;
static uint64_t observed = 197;
static int authority = MD_OK;

uint32_t mw_word() { return ++words == 1 ? 1 : words == 2 ? MD_KEY : 0; }
uint64_t mw_long() { return 195; }
int32_t mw_string(uint32_t slot) { return slot < 2 ? -1 : 1; }
int32_t mw_complete() { return 1; }
int32_t mw_elapsed() { return 0; }
int32_t mw_wait(uint64_t, uint32_t) { return MD_OK; }
uint64_t mw_generation() { return observed; }
int32_t mw_probe(uint32_t slot) { ++probes; return slot == 3 ? MD_OK : MD_UNMET; }
int32_t mw_validate() { return authority; }
int32_t mw_send(uint64_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t) {
    ++sends;
    return MD_UNKNOWN;
}

int main() {
    Binding stale{1, 195};
    Receipt receipt;
    assert(run_steps(stale, receipt, {100}) == MD_STALE);
    assert(stale.latest == 197 && !probes && !sends && !receipt.verified);

    Binding revoked{1, 195};
    words = 0;
    observed = 195;
    authority = MD_REFUSED;
    assert(run_steps(revoked, receipt, {100}) == MD_REFUSED);
    assert(probes == 2 && !sends && !receipt.verified);

    Binding uncertain{1, 195};
    words = 0;
    authority = MD_OK;
    assert(run_steps(uncertain, receipt, {100}) == MD_UNKNOWN);
    assert(uncertain.blocked && receipt.cause == MD_UNKNOWN && !receipt.verified && sends == 1);
    std::puts("stale before probes, revoked before send and unknown blocks binding passed");
}
