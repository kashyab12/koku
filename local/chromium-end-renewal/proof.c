#include <unistd.h>
// Single-use inherited pipe. Only the owner thread writes these fields.
static uint32_t discarded_binding;
static uint64_t discarded_generation;
static int entered;
int fixture_end(void) {
    return strings[2] && !strcmp(strings[2], "End");
}
void fixture_discard(uint32_t binding, uint64_t generation) {
    discarded_binding = binding;
    discarded_generation = generation;
}
// Called under the reply lock before publishing the ordinary stale receipt.
static void fixture_commit(int status, int cause, unsigned verified, uint64_t generation) {
    if (discarded_binding && !entered && !cancelled && !revoked &&
        status == MD_STALE && !cause && !verified && generation > discarded_generation) {
        const uint64_t proof[] = {active, discarded_binding, discarded_generation, generation};
        if (write(atoi(getenv("PROOF_FD")), proof, sizeof proof) != sizeof proof) _Exit(1);
    }
    discarded_binding = 0;
}
