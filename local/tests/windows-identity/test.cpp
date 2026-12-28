#include "identity.hpp"
#include <objbase.h>
#include <cstdio>
#include <stdexcept>
#include <thread>

using koku::windows::discovery;
#define CHECK(expr) do { if (!(expr)) { std::printf("FAIL line %d error %lu\n", __LINE__, GetLastError()); throw std::runtime_error(#expr); } } while (0)

struct events {
    HANDLE ready{}, next{};
    void init(const std::wstring& name, bool parent) {
        auto get = [&](const wchar_t* suffix) {
            auto id = L"Local\\" + name + suffix;
            HANDLE h = parent ? CreateEventW(nullptr, FALSE, FALSE, id.c_str()) :
                                OpenEventW(SYNCHRONIZE | EVENT_MODIFY_STATE, FALSE, id.c_str());
            CHECK(h && (!parent || GetLastError() != ERROR_ALREADY_EXISTS));
            return h;
        };
        ready = get(L"-ready");
        next = get(L"-next");
    }
    ~events() {
        if (ready) CloseHandle(ready);
        if (next) CloseHandle(next);
    }
};

static void fixture(const wchar_t* name) {
    wchar_t actual[64]{};
    DWORD bytes{};
    CHECK(GetUserObjectInformationW(GetThreadDesktop(GetCurrentThreadId()), UOI_NAME, actual, sizeof(actual), &bytes));
    CHECK(wcslen(actual) == 38 && actual[0] == L'{' && std::wstring(name).substr(0, 38) == actual);
    events e;
    e.init(name, false);
    auto make = [](const wchar_t* title) {
        HWND h = CreateWindowExW(WS_EX_NOACTIVATE, L"STATIC", title, WS_POPUP | WS_VISIBLE,
                                 0, 0, 40, 40, nullptr, nullptr, nullptr, nullptr);
        CHECK(h);
        return h;
    };
    HWND a = make(L"same"), b = make(L"same"), c = make(L"");
    auto step = [&] {
        CHECK(SetEvent(e.ready));
        CHECK(WaitForSingleObject(e.next, 15000) == WAIT_OBJECT_0);
    };
    step();
    CHECK(SetWindowTextW(c, L"renamed"));
    step();
    CHECK(DestroyWindow(a));
    HWND replacement = make(L"same");
    step();
    CHECK(DestroyWindow(replacement) && DestroyWindow(b) && DestroyWindow(c));
}

struct child : events {
    PROCESS_INFORMATION p{};
    void start(std::wstring desktop, const std::wstring& suffix) {
        auto name = desktop + suffix;
        init(name, true);
        wchar_t path[32768]{};
        DWORD n = GetModuleFileNameW(nullptr, path, 32768);
        CHECK(n && n < 32768);
        std::wstring args = L"\"" + std::wstring(path) + L"\" " + name;
        STARTUPINFOW s{};
        s.cb = sizeof(s);
        s.lpDesktop = desktop.data();
        CHECK(CreateProcessW(path, args.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                             nullptr, nullptr, &s, &p));
        wait();
    }
    void wait() {
        HANDLE handles[]{ready, p.hProcess};
        CHECK(WaitForMultipleObjects(2, handles, FALSE, 5000) == WAIT_OBJECT_0);
    }
    void advance() {
        CHECK(SetEvent(next));
        wait();
    }
    void finish() {
        CHECK(SetEvent(next));
        DWORD code{};
        CHECK(WaitForSingleObject(p.hProcess, 5000) == WAIT_OBJECT_0 &&
              GetExitCodeProcess(p.hProcess, &code) && code == 0);
    }
    ~child() {
        if (!p.hProcess) return;
        if (WaitForSingleObject(p.hProcess, 0) == WAIT_TIMEOUT) {
            TerminateProcess(p.hProcess, 1);
            WaitForSingleObject(p.hProcess, 5000);
        }
        CloseHandle(p.hThread);
        CloseHandle(p.hProcess);
    }
};

static void test(const std::wstring& desktop) {
    child first, second;
    first.start(desktop, L"-1");
    second.start(desktop, L"-2");
    discovery scope;
    CHECK(!scope.open(second.p.hProcess, first.p.hThread));
    CHECK(scope.open(first.p.hProcess, first.p.hThread));
    auto rows = scope.scan();
    CHECK(rows && rows->size() == 3);
    int same = 0, empty = 0;
    for (auto& r : *rows) {
        DWORD pid{};
        CHECK(GetWindowThreadProcessId(r.id.handle(), &pid) == first.p.dwThreadId);
        CHECK(pid == first.p.dwProcessId && scope.valid(r.id));
        for (auto& other : *rows)
            CHECK(&other == &r || other.id.handle() != r.id.handle());
        same += r.caption == L"same";
        empty += r.caption.empty();
    }
    CHECK(same == 2 && empty == 1);
    puts("PASS mismatched PID refused, 3 distinct handles, duplicate + untitled, 3 foreign excluded");
    first.advance();
    for (auto& r : *rows) CHECK(scope.valid(r.id));
    auto before = scope.scan();
    CHECK(before && before->size() == 3 && !scope.valid(rows->front().id));
    int renamed = 0;
    for (auto& r : *before) renamed += r.caption == L"renamed";
    CHECK(renamed == 1);
    puts("PASS rename preserves live identity, rescan retires old generation");
    first.advance();
    const auto end = GetTickCount64() + 5000;
    while (true) {
        MSG msg{};
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) DispatchMessageW(&msg);
        // All siblings, including the surviving renamed one, must be retired by the hook.
        bool retired = false;
        for (auto& r : *before)
            if (r.caption == L"renamed") retired = !scope.valid(r.id);
        if (retired) break;
        auto now = GetTickCount64();
        CHECK(now < end);
        CHECK(MsgWaitForMultipleObjects(0, nullptr, FALSE, DWORD(end-now), QS_ALLINPUT) == WAIT_OBJECT_0);
    }
    for (auto& r : *before) CHECK(!scope.valid(r.id));
    auto after = scope.scan();
    CHECK(after && after->size() == 3);
    int fresh = 0;
    for (auto& r : *after) {
        CHECK(scope.valid(r.id));
        bool seen = false;
        for (auto& old : *before) seen |= old.id.handle() == r.id.handle();
        fresh += !seen && r.caption == L"same";
    }
    CHECK(fresh == 1);
    puts("PASS replacement on same thread, WinEvent invalidation, fresh selection required");
    first.finish();
    CHECK(!scope.valid(after->front().id) && !scope.scan());
    scope.close();
    CHECK(scope.open(second.p.hProcess, second.p.hThread));
    auto others = scope.scan();
    CHECK(others && others->size() == 3 && !scope.valid(after->front().id));
    second.advance();
    second.advance();
    // No message pump here. Locate the destroyed fixture handle and check it first.
    int missing = 0;
    for (auto& r : *others) {
        if (!IsWindow(r.id.handle())) {
            CHECK(!scope.valid(r.id));
            ++missing;
        }
    }
    CHECK(missing == 1);
    for (auto& r : *others) CHECK(!scope.valid(r.id));
    puts("PASS destroyed HWND refused before pumping, snapshot retired");
    auto latest = scope.scan();
    CHECK(latest && latest->size() == 3 && scope.valid(latest->front().id));
    scope.close();
    CHECK(!scope.valid(latest->front().id));
    second.finish();
    puts("PASS process exit, cross-grant rejection, explicit close");
}

int wmain(int argc, wchar_t** argv) try {
    if (argc == 2) { fixture(argv[1]); return 0; }
    CHECK(argc == 1);
    GUID id{};
    wchar_t name[64]{};
    CHECK(CoCreateGuid(&id) == S_OK && StringFromGUID2(id, name, 64));
    HDESK desk = CreateDesktopW(name, nullptr, nullptr, 0, DESKTOP_CREATEWINDOW |
                              DESKTOP_READOBJECTS | DESKTOP_WRITEOBJECTS | DESKTOP_HOOKCONTROL, nullptr);
    CHECK(desk);
    bool passed = false;
    std::thread worker([&] {
        try {
            CHECK(SetThreadDesktop(desk));
            test(name);
            passed = true;
        } catch (const std::exception& e) { puts(e.what()); }
    });
    worker.join();
    CHECK(CloseDesktop(desk));
    return passed ? 0 : 1;
} catch (const std::exception& e) { puts(e.what()); return 1; }
