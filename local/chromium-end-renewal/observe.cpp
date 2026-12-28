        if (count == 1 && s.op == MD_KEY && fixture_end()) {
            mark_phase("renew");
            const auto fresh = observe(b, 0, budget);
            if (fresh != MD_OK) return fresh;
            if (b.latest != s.generation) {
                const auto remaining = budget.remaining();
                if (remaining < 0) return remaining;
                // The only path that can certify a discarded plan.
                // There is one step and no send precedes this return.
                fixture_discard(b.id, s.generation);
                return MD_STALE;
            }
        }
