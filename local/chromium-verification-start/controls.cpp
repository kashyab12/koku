// Exercise the staged RUN code in the guest with deterministic bridge replies.
#include "engine/test.inc"
#include <cassert>
enum Scenario { Change, Missing, Unrelated, Cancel, Deadline, NoDelivery,
                Uncertain, Stale, Lost, BadGeneration, Short, Other, Late };
static Scenario scenario;
static int now, words, probes, sends, waits, gated;
static uint64_t generation;
extern "C" {
void start_note(uint64_t) {}
void mark_phase(const char *) {}
void finish_note() {}
int fixture_end() { return scenario != Other; }
void fixture_discard(uint32_t,uint64_t) { assert(false); }
uint32_t mw_word() { return ++words==1 ? 1 : words==2 ? MD_KEY : 0; }
uint64_t mw_long() { return 3; }
int32_t mw_string(uint32_t i) { return i<2 ? -1 : 1; }
int32_t mw_complete() { return 1; }
int32_t mw_elapsed() { return now; }
int32_t mw_validate() { return MD_OK; }
uint64_t mw_generation() { return generation; }
int32_t mw_wait(uint64_t after,uint32_t timeout) {
    ++waits;
    if (!after) { assert(!timeout); return MD_OK; }
    assert(sends==1);
    if (probes==2) {
        assert(after==4 && ++gated==1);
        assert(timeout==(scenario==Short ? 0u : 14900u));
        switch(scenario) {
        case Missing: case Short: now+=timeout; return MD_TIMEOUT;
        case Cancel: now=-1; return MD_OK;
        case Deadline: now=20000; return MD_TIMEOUT;
        case Lost: return MD_STALE;
        case BadGeneration: return MD_OK;
        default: generation=7; return MD_OK;
        }
    }
    assert(probes==3 && after==7 && timeout==19900);
    if (scenario==Unrelated) { generation=8; return MD_OK; }
    assert(scenario==NoDelivery);
    now+=timeout;
    return MD_TIMEOUT;
}
int32_t mw_probe(uint32_t slot) {
    ++probes;
    if (probes==1) { assert(slot==3); return MD_OK; }
    assert(slot==6);
    if (probes==2) return MD_UNMET;
    assert(sends==1);
    if (scenario==Missing || scenario==Short) assert(waits==4 && generation==4);
    if (scenario==Stale) return MD_STALE;
    if (scenario==Late) now=20000;
    if (scenario==NoDelivery || (scenario==Unrelated && probes==3)) return MD_UNMET;
    return MD_OK;
}
int32_t mw_send(uint64_t gen,uint32_t op,uint32_t,uint32_t,uint32_t,uint32_t,uint32_t) {
    assert(++sends==1 && gen==3 && op==MD_KEY);
    generation=4;
    return scenario==Uncertain ? MD_UNKNOWN : MD_OK;
}
}
static void test(Scenario s,int cause,int expected) {
    Binding b{1,3};
    Receipt receipt{};
    scenario=s;
    now=s==Short ? 16000 : 100;
    generation=3;
    words=probes=sends=waits=gated=0;
    int result=run_steps(b,receipt,Budget{20000});
    assert(result==(cause ? MD_UNKNOWN : MD_OK) && receipt.cause==cause);
    assert(receipt.verified==unsigned(!cause) && b.blocked==bool(cause));
    assert(sends==1 && probes==expected && gated==(s!=Other && s!=Uncertain));
    std::printf("CONTROL %d cause=%d probes=%d sends=%d verified=%u\n",int(s),cause,probes,sends,receipt.verified);
}
int main() {
    test(Change,0,3); test(Missing,0,3); test(Unrelated,0,4);
    test(Cancel,MD_CANCELLED,2); test(Deadline,MD_TIMEOUT,2);
    test(NoDelivery,MD_TIMEOUT,3); test(Uncertain,MD_UNKNOWN,2);
    test(Stale,MD_STALE,3); test(Lost,MD_STALE,2); test(BadGeneration,MD_UNKNOWN,2);
    test(Short,0,3); test(Other,0,3); test(Late,MD_TIMEOUT,3);
    std::puts("PASS 13 controls");
}
