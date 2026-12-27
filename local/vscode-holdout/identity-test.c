// Exercise the real disposable bridge policy with a fake successful OPEN.
#include "engine/bridge.c"
#include <assert.h>

static int32_t accept(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    assert(pid && title && flags);
    *out = (md_session *)&started;
    return MD_OK;
}

static int policy(const char *title) {
    strings[0] = title;
    assert(mw_open(1, 1, 0, 0, 0) == MD_OK);
    strings[0] = NULL;
    return study_save();
}

int main(void) {
    p_md_open = accept;
    const char *dirty = "● Field report.md";
    strings[2] = "Control+s";
    strings[3] = "focused-textbox";
    strings[4] = strings[7] = "Field report.md";
    strings[5] = "East bank\n07:10\n";
    strings[6] = "window-title";
    setenv("MD_EDITOR_PILOT", "1", 1);
    unsetenv("STUDY_DRIFT");
    unsetenv("HOLDOUT_NAME");
    setenv("HOLDOUT_DIRTY", strings[5], 1);
    assert(policy(dirty) < 0);
    setenv("HOLDOUT_NAME", strings[4], 1);
    assert(policy(dirty) == 1);
    assert(policy("Field report.md") < 0);
    assert(policy("● Field reports.md") < 0);
    strings[4] = "Field reports.md";
    assert(policy(dirty) < 0);
    strings[4] = strings[7];
    strings[7] = "Field reports.md";
    assert(policy(dirty) < 0);
    strings[7] = strings[4];
    strings[5] = "East bank\n07:11\n";
    assert(policy(dirty) < 0);
    strings[5] = "East bank\n";
    assert(policy(dirty) < 0);
    strings[5] = getenv("HOLDOUT_DIRTY");
    assert(policy(dirty) == 1);
    puts("IDENTITY_OK");
}
