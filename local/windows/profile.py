from pathlib import Path
import sys
source = Path(sys.argv[1]).read_text()
header = """
#include <cstdio>
#include <exception>
namespace {
struct Trace {
    const char *label;
    LARGE_INTEGER begin{};
    Trace(const char *s) : label(s) { QueryPerformanceCounter(&begin); }
    ~Trace() {
        LARGE_INTEGER end{}, hz{};
        QueryPerformanceCounter(&end);
        QueryPerformanceFrequency(&hz);
        fprintf(stderr, "%s,%lld,%d\\n", label,
                (end.QuadPart - begin.QuadPart) * 1000000 / hz.QuadPart,
                std::uncaught_exceptions());
    }
};
}
"""
source = source.replace("namespace {", header + "namespace {", 1)
for label, prefix in [
    ('root', 'check(api->ElementFromHandle(hwnd'),
    ('modal', 'check(root->FindFirst('),
    ('selector', 'check(root->FindAll('),
    ('combined', 'check(root->FindAllBuildCache('),
    ('interaction', 'check(window->get_CurrentWindowInteractionState'),
    ('isModal', 'check(window->get_CurrentIsModal'),
    ('dispatchEdit', 'return edit->SetValue'),
    ('dispatchPress', 'return button->Invoke'),
]:
    start = source.find(prefix, source.index('Element resolve()'), source.index('std::string utf8'))
    if start >= 0:
        end = source.index(';', start) + 1
        source = source[:start] + '{ Trace timer("' + label + '"); ' + source[start:end] + ' }' + source[end:]
for marker,label in [('Element resolve() const {','resolve'), ('bool send = op != 0;', 'query')]:
    source = source.replace(marker,marker + ' Trace timer("' + label + '");')
source = source.replace('auto window = pattern<IUIAutomationWindowPattern>(root, UIA_WindowPatternId);',
'''auto window = [&] { Trace timer("pattern");
return pattern<IUIAutomationWindowPattern>(root, UIA_WindowPatternId); }();''')
Path(sys.argv[2]).write_text(source)
