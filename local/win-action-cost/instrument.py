"""Separate diagnostics so stderr writes never affect measured sessions."""
from pathlib import Path

def inject(text, marker, extra):
    assert text.count(marker) == 1, marker
    return text.replace(marker, marker + "\n" + extra)

cpp = Path("driver.cpp").read_text()
race = inject(cpp, "auto button = pattern<IUIAutomationInvokePattern>(e, UIA_InvokePatternId);", """
    auto mode = getenv("RACE");
    if (!mode)
        throw error;
    if (*mode == '4')
        md_cancel(&s);
    else if (!SendMessageW(hwnd, WM_APP + (*mode == '2' ? 3 : 4), *mode - '0', 0))
        throw error;
""")
Path("race.cpp").write_text(race)
p = Path("race.cmd")
p.write_text(p.read_text().replace("(1 2 3)", "(1 2 3 4)"))
p = Path("race.mjs")
p.write_text(p.read_text().replace('call("press"), -1', 'call("press"), process.env.RACE === "4" ? -5 : -1')
             .replace('"replacement"', '"replacement", "cancel"'))
for marker, label in [
    ("Element resolve() const {", "resolve"),
    ("std::string snapshot(md_session &s) {", "snapshot"),
    ("auto e = send ? s.targets.find(generation, type, target) : Element{};", "target"),
]:
    cpp = inject(cpp, marker, ('if (e) ' if label == "target" else '') + f'fprintf(stderr, "{label}\\n");')
for marker, label in [("return edit->SetValue", "edit"), ("return button->Invoke", "press")]:
    cpp = cpp.replace(marker, f'fprintf(stderr, "{label}\\n");\n    {marker}')
Path("action-count.cpp").write_text(cpp)
for build in ["paired", "stock"]:
    path = Path(build) / "worker.cpp"
    worker = inject(path.read_text(), "#include <span>", """
#include <chrono>
#include <cstdio>
struct Clock {
    using Time = std::chrono::steady_clock;
    Time::time_point last = Time::now();
    void mark(const char *label) {
        auto now = Time::now();
        std::fprintf(stderr, "%s %.4f\\n", label,
            std::chrono::duration<double, std::milli>(now - last).count());
        last = Time::now();
    }
};""")
    for marker, extra in [
        ("for (const auto& s : steps) {", "Clock phase;"),
        ("const auto pre = budget.checked(mw_probe(s.pre()));", 'phase.mark("authorityPre");'),
        ("if (post == MD_OK) return MD_REFUSED;", 'phase.mark("initialPost");'),
        ("const auto sent = mw_send(s.generation, s.op, s.slot, s.x, s.y, s.dx, s.dy);", 'phase.mark("dispatch");'),
        ("const auto result = sent == MD_OK ? verify(b, s.post(), budget) : sent;", 'phase.mark("verify");'),
    ]:
        worker = inject(worker, marker, extra)
    path.with_name("timed.cpp").write_text(worker)
p = Path("diagnostic.mjs")
p.write_text(p.read_text().replace('./paired.exe', './paired-timed.exe').replace('./worker.exe','./stock-timed.exe'))
