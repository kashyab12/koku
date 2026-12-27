// Built only against the patched disposable source. Simulate responses at
// the private worker boundary. The real request parser still runs.
#define main unused_worker
#include "engine/worker.cpp"
#undef main
#include <cassert>
#include <cstring>

static const char *scenario;
static int words, waits, sends, probes, titles;
static bool is(const char *name) { return !strcmp(scenario, name); }

extern "C" {
int32_t mw_elapsed() { return is("cancel") && probes ? -1 : 1; }
uint32_t mw_word() {
    const uint32_t values[] = {1, MD_KEY, 0, 0, 0, 0};
    return values[words++];
}
uint64_t mw_long() { return 7; }
int32_t mw_string(uint32_t i) { return i < 2 ? -1 : 1; }
int32_t mw_complete() { return 1; }
int study_save() { return !is("other key"); }
int32_t mw_wait(uint64_t, uint32_t) { ++waits; return MD_OK; }
uint64_t mw_generation() {
    if (is("churn")) return 7 + waits;
    if (is("stable stale") || (is("during") && waits == 1)) return 7;
    return 8;
}
int32_t mw_probe(uint32_t slot) {
    if (slot == 3) {
        ++probes;
        if (is("during") && probes == 1) return MD_STALE;
        if (is("stable stale")) return MD_STALE;
        if (is("changed focus") || is("duplicate")) return MD_REFUSED;
        if (is("decoy")) return MD_UNMET;
        return MD_OK;
    }
    assert(slot == 6);
    ++titles;
    if (sends) return is("verification") ? MD_STALE : MD_OK;
    return is("already saved") ? MD_OK : MD_UNMET;
}
int32_t mw_validate() { return is("revoked") ? MD_CANCELLED : MD_OK; }
int32_t mw_send(uint64_t gen, uint32_t op, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t) {
    assert(gen == 8 && op == MD_KEY && ++sends == 1 && titles == 1);
    if (is("last guard")) return MD_STALE;
    return is("uncertain") ? MD_UNKNOWN : MD_OK;
}
}

static void check(const char *name, int status, int count = 0, int cause = 0) {
    scenario = name;
    words = waits = sends = probes = titles = 0;
    Binding binding{1, is("old request") ? 8u : 7u};
    Receipt receipt;
    assert(run_steps(binding, receipt, Budget{20000}) == status);
    assert(sends == count && receipt.cause == cause);
    assert(binding.blocked == (cause != 0));
    assert(receipt.verified == (status == MD_OK ? 1u : 0u));
    if (is("during")) assert(probes == 2);
    if (is("churn")) assert(probes == 4);
}

int main() {
    check("old request", MD_STALE);
    check("other key", MD_STALE);
    check("before", MD_OK, 1);
    check("during", MD_OK, 1);
    check("churn", MD_STALE);
    check("stable stale", MD_STALE);
    check("changed focus", MD_REFUSED);
    check("duplicate", MD_REFUSED);
    check("decoy", MD_UNMET);
    check("already saved", MD_REFUSED);
    check("cancel", MD_CANCELLED);
    check("revoked", MD_CANCELLED);
    check("last guard", MD_STALE, 1);
    check("uncertain", MD_UNKNOWN, 1, MD_UNKNOWN);
    check("verification", MD_UNKNOWN, 1, MD_STALE);
    puts("WORKER_OK");
}
