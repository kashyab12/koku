#pragma once
#include "calc.hpp"

namespace mako::calc::detail {
class Once {
    bool spent = false;
public:
    Receipt run(auto prepare, auto dispatch, auto verify) noexcept {
        if (spent) return Receipt::refused;
        spent = true;
        try {
            if (!prepare()) {
                spent = false;
                return Receipt::refused;
            }
        } catch (...) {
            spent = false;
            return Receipt::refused;
        }
        try {
            dispatch();
            if (verify()) return Receipt::stored;
        } catch (...) {
            // A transport error does not prove that the write failed.
        }
        return Receipt::unknown;
    }
};
}
