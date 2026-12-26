#include <stdint.h>
extern "C" {
int32_t mw_start();
uint32_t mw_next();
uint32_t mw_word();
int32_t mw_string(uint32_t);
int32_t mw_complete();
int32_t mw_open(uint32_t, uint32_t);
int32_t mw_wait(uint64_t, uint32_t);
uint64_t mw_generation();
int32_t mw_read(uint32_t, uint32_t);
void mw_reply(int32_t, int32_t, uint64_t, uint32_t);
void mw_close();
}

int main() {
    if (mw_start() != 1) return 1;
    uint32_t binding = 0, high = 0;
    uint64_t gen = 0;
    while (auto id = mw_next()) {
        auto op = mw_word();
        auto budget = mw_word();
        auto target = mw_word();
        int32_t status = -1;
        if (id > high && budget == 5000 && target == binding) {
            if (op == 1 && !binding) {
                auto pid = mw_word();
                auto flags = mw_word();
                if (pid == 42 && !flags && mw_string(0) > 0 && mw_complete() == 1 &&
                    mw_open(pid, flags) == 1 && mw_wait(0, 0) == 1) {
                    gen = mw_generation();
                    binding = id;
                    status = 1;
                }
            } else if (op == 3 && binding && mw_word() == 4096 && mw_complete() == 1 &&
                       mw_wait(0, 0) == 1 && mw_generation() == gen &&
                       mw_read(0, 4096) == 1 && mw_wait(0, 0) == 1 && mw_generation() == gen) {
                status = 1;
            }
        }
        if (id > high) high = id;
        mw_reply(status, 0, gen, 0);
    }
    mw_close();
}
