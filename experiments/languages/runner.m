#import <AppKit/AppKit.h>
#include "md_driver.h"
#include <sys/resource.h>
#include <time.h>

// All buffers belong to this runner. Each kernel lives in a separate translation unit.
extern void tiles(const uint32_t *, size_t, const uint32_t *, size_t, uint64_t,
                  uint32_t *, size_t);
extern uint64_t lookup(const uint32_t *, size_t, uint32_t, uint32_t);
extern int32_t dispatch_one(md_session *);

static uint64_t now(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }
static void report(const char *name, unsigned count, uint64_t elapsed, uint64_t check) {
    struct rusage usage;
    assert(getrusage(RUSAGE_SELF, &usage) == 0);
    printf("%s,%u,%llu,%llu,%ld\n", name, count, elapsed, check, usage.ru_maxrss);
}

enum scenario { Success, Missing, Stale, Unverified, Timeout, Scenarios };
struct md_session {
    NSAccessibilityElement *element;
    enum scenario scenario;
    uint64_t generation;
    unsigned trace;
    bool changed;
};

int32_t md_wait(md_session *s, uint64_t after, uint32_t timeout, uint64_t *gen) {
    assert(!timeout && (!after || after == s->generation - 1));
    s->trace = 10 * s->trace + (after ? 4 : 1);
    if (after && s->scenario == Timeout) return MD_TIMEOUT;
    *gen = s->generation;
    return MD_OK;
}

int32_t md_probe(md_session *s, const char *role, const char *name, const char *value) {
    assert(!strcmp(role, "textbox") && !strcmp(name, "Filter"));
    assert(!strcmp(value, s->changed ? "new" : "old"));
    s->trace = 10 * s->trace + (s->changed ? 5 : 2);
    if (s->element) {
        NSAccessibilityElement *e = s->element;
        return [e.accessibilityRole isEqual:NSAccessibilityTextFieldRole] &&
               [e.accessibilityLabel isEqual:@"Filter"] &&
               [e.accessibilityValue isEqual:s->changed ? @"new" : @"old"];
    }
    return s->scenario != Missing && !(s->changed && s->scenario == Unverified);
}

int32_t md_send(md_session *s, uint64_t gen, int32_t op, const char *role, const char *name,
                const char *value, int32_t x, int32_t y, int32_t x2, int32_t y2) {
    assert(op == MD_SET && !strcmp(role, "textbox") && !strcmp(name, "Filter"));
    assert(!strcmp(value, "new") && !x && !y && !x2 && !y2 && !s->changed);
    s->trace = 10 * s->trace + 3;
    if (s->scenario == Stale) ++s->generation;
    if (gen != s->generation) return MD_STALE;
    if (s->element) s->element.accessibilityValue = @"new";
    s->changed = true;
    ++s->generation;
    return MD_OK;
}

enum mode { Mixed, Plain, AppKit };
static void actions(enum mode mode, unsigned count) {
    bool native = mode == AppKit;
    const int results[] = {MD_OK, MD_UNMET, MD_STALE, MD_UNKNOWN, MD_UNKNOWN};
    const unsigned traces[] = {12345, 12, 123, 12345, 1234};
    md_session s = {.generation = (1ULL << 34)};
    if (native)
        s.element = [NSAccessibilityElement accessibilityElementWithRole:NSAccessibilityTextFieldRole
                    frame:NSZeroRect label:@"Filter" parent:nil];
    assert(!native || s.element);
    uint64_t sum = 0, start = now();
    for (unsigned i = 0; i < count; ++i) {
        if (native) s.element.accessibilityValue = @"old";
        s.scenario = mode == Mixed ? i % Scenarios : Success;
        s.trace = 0;
        s.changed = false;
        int r = dispatch_one(&s);
        assert(r == results[s.scenario] && s.trace == traces[s.scenario]);
        sum += s.trace;
    }
    uint64_t elapsed = now() - start;
    if (count > 1000) report(native ? "appkit" : mode == Mixed ? "guard" : "success", count, elapsed, sum);
}

static void tree(unsigned count) {
    enum { N = 8192, Q = 1024 };
    uint32_t nodes[2 * N], roles[Q], names[Q], expected[Q];
    for (unsigned i = 0; i < N; ++i) {
        nodes[2*i] = i % 11;
        nodes[2*i+1] = i / 8;
    }
    for (unsigned q = 0; q < Q; ++q) {
        unsigned i = (q * 6151 + 41) % N;
        roles[q] = i % 11;
        names[q] = q % 4 ? i / 8 : N;
        expected[q] = q % 4 ? i : N;
    }
    uint64_t sum = 0, start = now();
    for (unsigned j = 0; j < count; ++j) {
        unsigned q = j % Q;
        uint64_t at = lookup(nodes, 2*N, roles[q], names[q]);
        assert(at == expected[q]);
        sum += at;
    }
    uint64_t elapsed = now() - start;
    if (count > Q) report("lookup", count, elapsed, sum);
}

static void frame(bool dense) {
    enum { W = 2560, H = 1440, N = W*H, T = N/1024, BATCH = 16 };
    uint32_t *a = malloc(N * sizeof(*a)), *b = malloc(N * sizeof(*b));
    uint32_t expected[T] = {0}, mask[T] = {0};
    assert(a && b);
    for (unsigned i = 0; i < N; ++i) {
        a[i] = 0xff000000 | ((i * 2654435761u) & 0xffffff);
        unsigned tile = i / (W*32) * (W/32) + i % W / 32;
        bool edit = dense ? tile % 10 != 0 : tile % 100 == 0 && i % 32 == 31 && i/W%32 == 31;
        b[i] = a[i] ^ (edit ? 0x800001 : 0);
        expected[tile] |= edit;
    }
    for (int i = 0; i < 3; ++i) tiles(a, N, b, N, W, mask, T);
    assert(!memcmp(mask, expected, sizeof(mask)));
    memset(mask, 0xff, sizeof(mask));
    uint64_t start = now();
    for (int i = 0; i < BATCH; ++i) tiles(a, N, b, N, W, mask, T);
    uint64_t elapsed = now() - start;
    assert(!memcmp(mask, expected, sizeof(mask)));
    unsigned changed = 0;
    for (int i = 0; i < T; ++i) changed += mask[i];
    report(dense ? "dense" : "sparse", BATCH, elapsed, changed);
    free(a);
    free(b);
}

int main(int argc, char **argv) {
    assert(argc == 2);
    @autoreleasepool {
        actions(Mixed, 1000);
        actions(Mixed, 250000);
        actions(Plain, 1000);
        actions(Plain, 250000);
        actions(AppKit, 1000);
        actions(AppKit, 10000);
        tree(1024);
        tree(4096);
        frame(argv[1][0] == '1');
        frame(argv[1][0] != '1');
    }
}
