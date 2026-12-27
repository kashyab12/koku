// Compiled only into the disposable desktop matrix worker.
// Wait once before verification. A quiet interval never verifies a key.
static int32_t settle(Binding& b, Budget budget) {
    const auto started = mw_elapsed();
    if (started < 0) return MD_CANCELLED;
    constexpr int interval = 800;
    for (int i = 0; i < 256; ++i) {
        const auto left = budget.remaining();
        if (left < 0) return left;
        const auto now = mw_elapsed();
        if (now < 0) return MD_CANCELLED;
        if ((left && left <= interval) || now - started > 4000 - interval)
            return MD_TIMEOUT;
        const auto status = budget.checked(mw_wait(b.latest, interval));
        if (status == MD_TIMEOUT) {
            const auto end = mw_elapsed();
            if (end < 0) return MD_CANCELLED;
            if (end - now < interval || end - started > 4000) return MD_TIMEOUT;
            return budget.checked(MD_OK);
        }
        if (status != MD_OK) return status;
        const auto generation = mw_generation();
        if (generation <= b.latest) return MD_UNKNOWN;
        b.latest = generation;
    }
    return MD_TIMEOUT;
}
