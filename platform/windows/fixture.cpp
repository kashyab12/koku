#define WINVER 0x0A00
// The test launches another copy of itself so UIA always crosses a process boundary.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include "md_driver.h"
#include <vector>
#include <thread>

namespace {
constexpr wchar_t fixtureClass[] = L"DriverTestWindow";
constexpr UINT counts = WM_APP + 1, block = WM_APP + 2, duplicate = WM_APP + 3;
HANDLE signalEvent;
int presses, edits;
constexpr UINT pointerState = WM_APP + 4;
int observed = 0;
bool down = false;

LRESULT CALLBACK procedure(HWND hwnd, UINT msg, WPARAM w, LPARAM l) {
    switch (msg) {
    case WM_MOUSEMOVE:
        if (LOWORD(l) == 330 && HIWORD(l) == 40) {
            observed |= 1;
            SetEvent(signalEvent);
        }
        if (down && (w & MK_LBUTTON))
            observed |= 2;
        return 0;
    case WM_LBUTTONDOWN:
        down = true;
        return 0;
    case WM_LBUTTONUP:
        if (down && LOWORD(l) == 330 && HIWORD(l) == 110)
            observed |= 4;
        down = false;
        SetEvent(signalEvent);
        return 0;
    case WM_MOUSEWHEEL:
        if (GET_WHEEL_DELTA_WPARAM(w) == -WHEEL_DELTA)
            observed |= 8;
        SetEvent(signalEvent);
        return 0;
    case pointerState:
        return observed;
    case WM_COMMAND:
        if (LOWORD(w) == 10 && HIWORD(w) == BN_CLICKED) {
            ++presses;
            SetEvent(signalEvent);
        }
        if (LOWORD(w) == 11 && HIWORD(w) == EN_CHANGE)
            ++edits;
        return 0;
    case counts:
        return MAKELONG(presses, edits);
    case block: {
        static HWND popup = nullptr;
        if (w) {
            popup = CreateWindowW(L"STATIC", L"Blocked", WS_POPUP | WS_CAPTION, 70, 70, 250, 100, hwnd,
                                  nullptr, GetModuleHandleW(nullptr), nullptr);
            if (!popup)
                return 0;
            EnableWindow(hwnd, FALSE);
            ShowWindow(popup, SW_SHOWNOACTIVATE);
        } else {
            EnableWindow(hwnd, TRUE);
            DestroyWindow(popup);
            popup = nullptr;
        }
        return 1;
    }
    case duplicate: {
        auto h = CreateWindowW(fixtureClass, L"Driver fixture", WS_OVERLAPPEDWINDOW, 100, 100, 400, 300,
                               nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
        if (!h)
            return 0;
        ShowWindow(h, SW_SHOWNOACTIVATE);
        return 1;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, w, l);
}

int child() {
    HINSTANCE module = GetModuleHandleW(nullptr);
    WNDCLASSW wc{};
    wc.lpfnWndProc = procedure;
    wc.hInstance = module;
    wc.lpszClassName = fixtureClass;
    wc.hbrBackground = reinterpret_cast<HBRUSH>(COLOR_WINDOW + 1);
    if (!RegisterClassW(&wc))
        return 2;
    HWND root = CreateWindowW(fixtureClass, L"Driver fixture", WS_OVERLAPPEDWINDOW, 50, 50, 380, 390,
                              nullptr, nullptr, module, nullptr);
    if (!root)
        return 2;
    int y = 10;
    auto add = [&](int id, const wchar_t *cls, const wchar_t *caption, DWORD flags) {
        HWND h = CreateWindowExW(0, cls, caption, WS_VISIBLE | WS_CHILD | flags, 12, y, 300, 26, root,
                                 reinterpret_cast<HMENU>(INT_PTR(id)), module, nullptr);
        if (!h)
            ExitProcess(2);
        y += 30;
        return h;
    };
    add(1, L"STATIC", L"Entry", 0);
    add(11, L"EDIT", L"seed", WS_TABSTOP | WS_BORDER);
    add(10, L"BUTTON", L"Commit", WS_TABSTOP);
    add(12, L"BUTTON", L"Twin", WS_TABSTOP);
    add(13, L"BUTTON", L"Twin", WS_TABSTOP);
    add(14, L"BUTTON", L"Disabled", WS_TABSTOP | WS_DISABLED);
    add(2, L"STATIC", L"Locked", 0);
    add(15, L"EDIT", L"fixed", WS_TABSTOP | ES_READONLY);
    add(3, L"STATIC", L"Private", 0);
    add(16, L"EDIT", L"DO_NOT_EXPORT", WS_TABSTOP | ES_PASSWORD);
    ShowWindow(root, SW_SHOWNOACTIVATE);
    UpdateWindow(root);
    edits = 0;
    SetEvent(signalEvent);
    MSG msg{};
    while (GetMessageW(&msg, nullptr, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    return 0;
}

struct Fixture {
    DWORD pid;
    HWND root;
};
BOOL CALLBACK findFixture(HWND h, LPARAM p) {
    auto &info = *reinterpret_cast<Fixture *>(p);
    DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    wchar_t cls[128]{};
    if (pid == info.pid && GetClassNameW(h, cls, 128) && !wcscmp(cls, fixtureClass)) {
        info.root = h;
        return FALSE;
    }
    return TRUE;
}

int failures = 0;
void expect(const char *test, LRESULT actual, LRESULT wanted) {
    if (actual != wanted) {
        ++failures;
        std::fprintf(stderr, "%s got %lld, expected %lld\n", test, static_cast<long long>(actual),
                     static_cast<long long>(wanted));
    }
}

int run(bool foreground) {
    SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
    signalEvent = CreateEventW(&sa, FALSE, FALSE, nullptr);
    wchar_t exe[32768]{};
    DWORD size = GetModuleFileNameW(nullptr, exe, 32768);
    if (!signalEvent || !size || size >= 32768)
        return 2;
    auto cmd = std::wstring(L"\"") + exe + L"\" --fixture " +
               std::to_wstring(reinterpret_cast<UINT_PTR>(signalEvent));
    PROCESS_INFORMATION pi{};
    STARTUPINFOW si{};
    si.cb = sizeof(si);
    if (!CreateProcessW(exe, cmd.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr, nullptr, &si,
                        &pi))
        return 2;
    CloseHandle(pi.hThread);
    Fixture fixture{pi.dwProcessId, nullptr};
    if (WaitForSingleObject(signalEvent, 10000) == WAIT_OBJECT_0)
        EnumWindows(findFixture, reinterpret_cast<LPARAM>(&fixture));
    HWND root = fixture.root;
    if (!root) {
        std::fprintf(stderr, "Fixture did not start\n");
        TerminateProcess(pi.hProcess, 2);
        return 2;
    }
    const int32_t pid = static_cast<int32_t>(pi.dwProcessId);
    const char *title = "Driver fixture";
    md_session *s = nullptr;
    expect("bad flags", md_open(pid, title, 2, &s), MD_REFUSED);
    expect("title case", md_open(pid, "Driver Fixture", 0, &s), MD_UNMET);
    expect("open", md_open(pid, title, 0, &s), MD_OK);
    if (!s) {
        PostMessageW(root, WM_CLOSE, 0, 0);
        return 2;
    }
    auto current = [&] {
        uint64_t g = 0;
        expect("current", md_wait(s, 0, 0, &g), MD_OK);
        return g;
    };
    auto probe = [&](const char *role, const char *name, const char *value = nullptr) {
        return md_probe(s, role, name, value);
    };
    auto click = [&](const char *name) {
        return md_send(s, current(), MD_PRESS, "button", name, nullptr, 0, 0, 0, 0);
    };
    auto write = [&](const char *role, const char *name, const char *value) {
        return md_send(s, current(), MD_SET, role, name, value, 0, 0, 0, 0);
    };
    uint64_t g = 0;
    expect("zero deadline", md_wait(s, UINT64_MAX, 0, &g), MD_TIMEOUT);
    expect("timeout", md_wait(s, UINT64_MAX, 15, &g), MD_TIMEOUT);
    expect("no epoch", md_send(s, 0, MD_PRESS, "button", "Commit", nullptr, 0, 0, 0, 0), MD_STALE);
    for (auto op : {MD_CLICK, MD_MOVE, MD_DRAG, MD_KEY, MD_TEXT, MD_SCROLL})
        expect("foreground opt in", md_send(s, current(), op, nullptr, nullptr, "A", 5, 5, 10, 10),
               MD_REFUSED);
    uint32_t w = 0, h = 0, used = 0;
    expect("size", md_frame(s, nullptr, 0, &w, &h), MD_UNMET);
    RECT rect{};
    GetWindowRect(root, &rect);
    expect("width", w, rect.right - rect.left);
    expect("height", h, rect.bottom - rect.top);
    std::vector<uint8_t> pixels(w * h * 4);
    expect("frame", md_frame(s, pixels.data(), uint32_t(pixels.size()), &w, &h), MD_OK);
    if (!pixels.empty())
        expect("opaque", pixels.back(), 255);
    char guard = '!';
    expect("tree bytes", md_tree(s, &guard, 1, &used), MD_UNMET);
    expect("untouched", guard, '!');
    std::string tree(used, ' ');
    expect("tree", md_tree(s, tree.data(), used, &used), MD_OK);
    expect("edit in tree", tree.find("seed") != std::string::npos, true);
    expect("secret omitted", tree.find("DO_NOT_EXPORT") == std::string::npos, true);
    expect("label", probe("label", "Entry", "Entry"), 1);
    expect("name case", probe("button", "commit"), 0);
    expect("button", probe("button", "Commit"), 1);
    expect("caption mismatch", probe("button", "Commit", "Other"), 0);
    expect("text", probe("textbox", "Entry", "seed"), 1);
    expect("different text", probe("textbox", "Entry", "Seed"), 0);
    expect("ambiguous", probe("button", "Twin"), -1);
    expect("ambiguous press", click("Twin"), -1);
    expect("disabled", click("Disabled"), -1);
    expect("missing", click("Absent"), -1);
    expect("invalid UTF8", click("\xff"), -1);
    expect("password", probe("textbox", "Private"), -1);
    expect("read only", write("textbox", "Locked", "abc"), -1);
    expect("invalid label write", write("label", "Entry", "abc"), MD_UNSUPPORTED);
    const char *value = "caf\xc3\xa9";
    auto before = current();
    expect("write", write("textbox", "Entry", value), 1);
    expect("observed change", md_wait(s, before, 2000, &g), MD_OK);
    expect("old generation", md_send(s, before, MD_PRESS, "button", "Commit", nullptr, 0, 0, 0, 0),
           MD_STALE);
    expect("read back", probe("textbox", "Entry", value), 1);
    expect("invoke", click("Commit"), 1);
    expect("invoke completed", WaitForSingleObject(signalEvent, 5000), WAIT_OBJECT_0);
    expect("one click and edit", SendMessageW(root, counts, 0, 0), MAKELONG(1, 1));
    expect("disable owner", SendMessageW(root, block, 1, 0), 1);
    expect("blocked lookup", probe("button", "Commit"), -1);
    expect("blocked", click("Commit"), -1);
    SendMessageW(root, block, 0, 0);
    expect("unblocked", probe("button", "Commit"), 1);
    md_session *other = nullptr;
    expect("open cancellable", md_open(pid, title, MD_ALLOW_FOREGROUND, &other), MD_OK);
    if (other) {
        std::thread waiting(
            [&] { expect("wait cancelled", md_wait(other, UINT64_MAX, 5000, &g), MD_CANCELLED); });
        md_cancel(other);
        waiting.join();
        expect("sticky cancellation", md_probe(other, "button", "Commit", nullptr), MD_CANCELLED);
        md_close(other);
    }
    if (foreground) {
        // Explicit lab-only mode on a disposable interactive desktop.
        expect("foreground", SetForegroundWindow(root) != 0, true);
        md_session *input = nullptr;
        expect("input session", md_open(pid, title, MD_ALLOW_FOREGROUND, &input), MD_OK);
        if (input) {
            POINT point{0, 0};
            auto edit = GetDlgItem(root, 11);
            RECT control{};
            GetWindowRect(edit, &control);
            point.x = (control.left + control.right) / 2 - rect.left;
            point.y = (control.top + control.bottom) / 2 - rect.top;
            auto dispatch = [&](int op, const char *data, int x, int y, int x2 = 0, int y2 = 0) {
                expect("input generation", md_wait(input, 0, 0, &g), MD_OK);
                return md_send(input, g, op, nullptr, nullptr, data, x, y, x2, y2);
            };
            expect("invalid point", dispatch(MD_CLICK, nullptr, -1, 2), MD_REFUSED);
            POINT canvas{330, 40};
            ClientToScreen(root, &canvas);
            canvas.x -= rect.left;
            canvas.y -= rect.top;
            auto observedByChild = [&](int mask) {
                auto deadline = GetTickCount64() + 3000;
                while ((SendMessageW(root, pointerState, 0, 0) & mask) != mask) {
                    auto now = GetTickCount64();
                    if (now >= deadline ||
                        WaitForSingleObject(signalEvent, DWORD(deadline - now)) != WAIT_OBJECT_0)
                        return false;
                }
                return true;
            };
            expect("move", dispatch(MD_MOVE, nullptr, canvas.x, canvas.y), MD_OK);
            expect("moved", observedByChild(1), true);
            expect("drag", dispatch(MD_DRAG, nullptr, canvas.x, canvas.y, canvas.x, canvas.y + 70),
                   MD_OK);
            expect("dragged", observedByChild(6), true);
            expect("scroll", dispatch(MD_SCROLL, nullptr, canvas.x, canvas.y, 0, 1), MD_OK);
            expect("scrolled down", observedByChild(8), true);
            expect("click edit", dispatch(MD_CLICK, nullptr, point.x, point.y), MD_OK);
            auto until = GetTickCount64() + 3000;
            GUITHREADINFO info{};
            info.cbSize = sizeof(info);
            while (GetTickCount64() < until && GetGUIThreadInfo(0, &info) && info.hwndFocus != edit)
                md_wait(input, g, 50, &g);
            expect("edit focus", info.hwndFocus == edit, true);
            if (info.hwndFocus == edit) {
                expect("bad chord", dispatch(MD_KEY, "Alt+Tab", 0, 0), MD_UNSUPPORTED);
                expect("select all", dispatch(MD_KEY, "Control+A", 0, 0), MD_OK);
                expect("type", dispatch(MD_TEXT, "lab", 0, 0), MD_OK);
                until = GetTickCount64() + 3000;
                while (GetTickCount64() < until && probe("textbox", "Entry", "lab") == MD_UNMET)
                    md_wait(input, g, 50, &g);
                expect("typed", probe("textbox", "Entry", "lab"), MD_OK);
            }
            md_close(input);
        }
    }
    expect("second window", SendMessageW(root, duplicate, 0, 0), 1);
    expect("duplicate title", click("Commit"), -1);
    if (!foreground)
        expect("no extra events", SendMessageW(root, counts, 0, 0), MAKELONG(1, 1));
    md_session *duplicateSession = nullptr;
    expect("duplicate bind", md_open(pid, title, 0, &duplicateSession), MD_REFUSED);
    md_close(duplicateSession);
    PostMessageW(root, WM_CLOSE, 0, 0);
    if (WaitForSingleObject(pi.hProcess, 5000) != WAIT_OBJECT_0) {
        TerminateProcess(pi.hProcess, 2);
        ++failures;
    }
    expect("closed", probe("button", "Commit"), MD_STALE);
    expect("closed write", md_send(s, 1, MD_PRESS, "button", "Commit", nullptr, 0, 0, 0, 0), MD_STALE);
    md_close(s);
    CloseHandle(pi.hProcess);
    CloseHandle(signalEvent);
    std::printf("%d failures\n", failures);
    return failures ? 1 : 0;
}
} // namespace

int main(int argc, char **argv) {
    if (!SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2))
        return 2;
    if (argc == 3 && std::string(argv[1]) == "--fixture") {
        signalEvent = reinterpret_cast<HANDLE>(UINT_PTR(std::strtoull(argv[2], nullptr, 10)));
        return child();
    }
    return run(argc == 2 && std::string(argv[1]) == "--foreground");
}
