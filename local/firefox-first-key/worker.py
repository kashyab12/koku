"""Extend the staged run_steps unit test with first-probe budget boundaries."""
from pathlib import Path
import sys

src = (Path(__file__).resolve().parents[1] / "firefox-property-check/worker-test.cpp").read_text() if len(sys.argv)==1 else Path(sys.argv[1]).read_text()
src = src.replace("int32_t mw_elapsed() { return 0; }", """static int elapsed, latency, pre;
int32_t mw_elapsed() { return elapsed; }""").replace("++probes; return slot == 3 ? MD_OK", """++probes;
    elapsed += latency;
    return slot == 3 ? pre""")
print(src.replace("    Binding stale", """    observed = 195;
    for (auto [time, status, want] : {std::tuple<int,int,int>{1639, MD_UNKNOWN, MD_UNKNOWN},
                                     {5001, MD_TIMEOUT, MD_TIMEOUT}, {-1, MD_OK, MD_CANCELLED},
                                     {20000, MD_UNKNOWN, MD_TIMEOUT}, {20001, MD_OK, MD_TIMEOUT}}) {
        Binding fresh{1, 195};
        Receipt result;
        pre = status;
        latency = time;
        assert(run_steps(fresh, result, {20000}) == want);
        assert(probes == 1 && !sends && !result.cause && !result.verified);
        elapsed = probes = words = 0;
    }
    latency = 0;
    pre = MD_OK;
    observed = 197;
    Binding stale""").replace("#include <cassert>", "#include <cassert>\n#include <tuple>"))
