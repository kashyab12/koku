#include <cstdint>
#include <cstring>
#include <sys/resource.h>

using std::size_t;
struct Row {
    uint32_t owner, offset, length;
    uint16_t role, flags;
};
static_assert(sizeof(Row) == 16);

// The caller lends two immutable, initialized arrays for this call.
extern "C" int32_t cpp_scan(const Row *rows, size_t n, const uint8_t *pool, size_t bytes) {
    if (!n || n > 4096 || bytes > 1048576) return -1;
    int32_t found = 0;
    for (size_t i = 0; i < n; ++i) {
        const Row &r = rows[i];
        const size_t start = r.offset;
        if (r.owner != 42 || r.flags > 1 || start > bytes || r.length > bytes - start)
            return -1;
        if (r.role == 7 && r.length == 8 && !std::memcmp(pool + start, "Continue", 8)) {
            if (found || r.flags) return -1;
            found = static_cast<int32_t>(i + 1);
        }
    }
    return found;
}

extern "C" int64_t usage(int64_t *rss) {
    rusage r{};
    if (getrusage(RUSAGE_SELF, &r)) return -1;
    *rss = r.ru_maxrss; // bytes on Darwin
    return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000LL +
           r.ru_utime.tv_usec + r.ru_stime.tv_usec;
}
