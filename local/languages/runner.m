#import "Native.h"
#include <time.h>

typedef uint64_t Batch(md_session *, uint64_t, int32_t, uint64_t, uint64_t);
extern Batch cpp_batch, rust_batch, swift_batch, blood_batch;
static Batch *const batches[] = {cpp_batch, rust_batch, swift_batch, blood_batch};

int main(void) {
    @autoreleasepool {
        // No PID, window, observer, event loop or desktop. Only md_wait's state.
        MDTarget * __attribute__((objc_precise_lifetime)) active = [MDTarget new];
        MDTarget * __attribute__((objc_precise_lifetime)) stopped = [MDTarget new];
        active->condition = [NSCondition new];
        stopped->condition = [NSCondition new];
        const uint64_t generation = (1ULL << 34) + 7;
        active->generation = stopped->generation = generation;
        md_session *live = (__bridge md_session *)active;
        md_session *cancelled = (__bridge md_session *)stopped;
        md_cancel(cancelled);
        const int32_t expected[] = {MD_OK, MD_TIMEOUT, MD_CANCELLED};
        int task, lang, single;
        while (scanf("%d%d%d", &task, &lang, &single) == 3) {
            if (lang < 0 || lang >= 4 || task < 0 || task >= 3) return 2;
            md_session *s = task == 2 ? cancelled : live;
            uint64_t after = task == 1 ? generation : 0;
            Batch *batch = batches[lang];
            const uint64_t count = 50000;
            uint64_t start = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
            uint64_t checked = 0;
            if (single) {
                while (checked < count) {
                    if (batch(s, after, expected[task], generation, 1) != 1) return 1;
                    ++checked;
                }
            } else {
                checked = batch(s, after, expected[task], generation, count);
            }
            uint64_t elapsed = clock_gettime_nsec_np(CLOCK_UPTIME_RAW) - start;
            if (checked != count || !elapsed) return 1;
            printf("%llu,%llu\n", checked, elapsed);
        }
        // Negative controls catch wrappers that skip either result check.
        for (int i = 0; i < 4; ++i) {
            if (batches[i](live, 0, MD_TIMEOUT, generation, 1) ||
                batches[i](live, 0, MD_OK, 7, 1)) return 1;
        }
    }
    return 0;
}
