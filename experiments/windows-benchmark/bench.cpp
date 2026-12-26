#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "md_driver.h"

// Never attach to or switch the input desktop. Give the process tree one deadline.
static int launch() {
    char name[64];
    sprintf(name, "PrivateBench%lu", GetCurrentProcessId());
    HDESK desk = CreateDesktopA(name, nullptr, nullptr, 0, GENERIC_ALL, nullptr);
    HANDLE job = CreateJobObjectA(nullptr, nullptr);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION info{};
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!desk || !job ||
        !SetInformationJobObject(job, JobObjectExtendedLimitInformation, &info, sizeof(info)) ||
        !SetEnvironmentVariableA("BENCH_DESKTOP", name))
        return 2;
    STARTUPINFOA si{};
    si.cb = sizeof(si);
    si.lpDesktop = name;
    PROCESS_INFORMATION p{};
    char cmd[] = "node.exe run.mjs";
    if (!CreateProcessA(nullptr, cmd, nullptr, nullptr, FALSE, CREATE_NO_WINDOW | CREATE_SUSPENDED,
                        nullptr, nullptr, &si, &p))
        return 3;
    if (!AssignProcessToJobObject(job, p.hProcess) || ResumeThread(p.hThread) == DWORD(-1)) {
        TerminateProcess(p.hProcess, 4);
        return 4;
    }
    DWORD code = 5;
    if (WaitForSingleObject(p.hProcess, 90000) == WAIT_OBJECT_0)
        GetExitCodeProcess(p.hProcess, &code);
    CloseHandle(p.hThread);
    CloseHandle(p.hProcess);
    CloseHandle(job);
    CloseDesktop(desk);
    return int(code);
}

static const char title[] = "UIA sample";
static int presses;
static LRESULT CALLBACK proc(HWND w, UINT msg, WPARAM a, LPARAM b) {
    if (msg == WM_COMMAND && (LOWORD(a) == 12 || LOWORD(a) == 13) && HIWORD(a) == BN_CLICKED)
        ++presses;
    if (msg == WM_APP)
        return presses;
    if (msg == WM_APP + 1) {
        NotifyWinEvent(EVENT_OBJECT_NAMECHANGE, w, OBJID_WINDOW, CHILDID_SELF);
        return 1;
    }
    if (msg == WM_APP + 2) {
        ShowWindow(w, a ? SW_SHOWMINNOACTIVE : SW_SHOWNOACTIVATE);
        return IsIconic(w) == BOOL(a);
    }
    if (msg == WM_APP + 3)
        return CreateWindowW(L"BUTTON", L"Add", WS_VISIBLE | WS_CHILD | BS_PUSHBUTTON,
                             12, 110, 300, 24, w, reinterpret_cast<HMENU>(13),
                             GetModuleHandleW(nullptr), nullptr) != nullptr;
    if (msg == WM_DESTROY)
        PostQuitMessage(0);
    return DefWindowProcW(w, msg, a, b);
}

static int fixture() {
    WNDCLASSW wc{};
    wc.lpfnWndProc = proc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"SampleBench";
    wc.hbrBackground = GetSysColorBrush(COLOR_WINDOW);
    if (!RegisterClassW(&wc))
        return 6;
    bool popup = getenv("BENCH_POPUP") != nullptr;
    HWND root = CreateWindowExW(WS_EX_NOACTIVATE, wc.lpszClassName, L"UIA sample",
                                popup ? WS_POPUP : WS_OVERLAPPEDWINDOW, 50, 50, popup ? 340 : 360,
                                popup ? 140 : 200, nullptr, nullptr, wc.hInstance, nullptr);
    auto add = [&](int id, const wchar_t *cls, const wchar_t *label, int y, DWORD style) {
        return CreateWindowW(cls, label, WS_VISIBLE | WS_CHILD | style, 12, y, 300, 26, root,
                             reinterpret_cast<HMENU>(INT_PTR(id)), wc.hInstance, nullptr);
    };
    if (!root || !add(10, L"STATIC", L"Entry", 10, 0) ||
        !add(11, L"EDIT", L"seed", 42, WS_TABSTOP | WS_BORDER) ||
        !add(12, L"BUTTON", L"Add", 80, WS_TABSTOP | BS_PUSHBUTTON))
        return 7;
    ShowWindow(root, SW_SHOWNOACTIVATE);
    UpdateWindow(root);
    printf("%llu\n", (unsigned long long)root);
    MSG m;
    while (GetMessageW(&m, nullptr, 0, 0) > 0) {
        TranslateMessage(&m);
        DispatchMessageW(&m);
    }
    return 0;
}

static int adapter(int pid, HWND root) {
    DWORD owner{};
    GetWindowThreadProcessId(root, &owner);
    md_session *s = nullptr;
    if (owner != DWORD(pid) || md_open(pid, title, 0, &s) != MD_OK)
        return 8;
    puts("ready");
    char cmd[128], tree[65536];
    uint64_t gen{};
    while (fgets(cmd, sizeof(cmd), stdin)) {
        cmd[strcspn(cmd, "\r\n")] = 0;
        if (!strcmp(cmd, "audit")) {
            char value[128]{};
            if (!SendDlgItemMessageA(root, 11, WM_GETTEXT, sizeof(value), (LPARAM)value))
                return 9;
            printf("[\"%s\",%d]\n", value, int(SendMessageW(root, WM_APP, 0, 0)));
        } else if (!strcmp(cmd, "tree") || !strcmp(cmd, "prepare")) {
            uint32_t used{};
            int rc = cmd[0] == 'p' ? md_wait(s, 0, 0, &gen) : MD_OK;
            if (rc == MD_OK)
                rc = md_tree(s, tree, sizeof(tree), &used);
            if (rc == MD_OK)
                printf("%.*s\n", int(used), tree);
            else
                printf("%d\n", rc);
        } else if (!strcmp(cmd, "duplicate")) {
            if (!SendMessageW(root, WM_APP + 3, 0, 0))
                return 14;
            printf("%d\n", md_probe(s, "button", "Add", nullptr));
        } else if (!strcmp(cmd, "invalidate")) {
            uint64_t observed{};
            if (!SendMessageW(root, WM_APP + 1, 0, 0) ||
                md_wait(s, gen, 2000, &observed) != MD_OK || observed <= gen)
                return 12;
            puts("true");
        } else if (!strcmp(cmd, "minimize") || !strcmp(cmd, "restore")) {
            if (!SendMessageW(root, WM_APP + 2, cmd[0] == 'm', 0))
                return 13;
            puts("true");
        } else if (!strcmp(cmd, "press")) {
            printf("%d\n", md_send(s, gen, MD_PRESS, "button", "Add", nullptr, 0, 0, 0, 0));
        } else if (!strncmp(cmd, "edit ", 5)) {
            printf("%d\n", md_send(s, gen, MD_SET, "textbox", "Entry", cmd + 5, 0, 0, 0, 0));
        } else
            break;
    }
    md_close(s);
    return 0;
}

int main(int argc, char **argv) {
    setvbuf(stdout, nullptr, _IONBF, 0);
    if (argc == 1)
        return launch();
    char name[128]{};
    auto expected = getenv("BENCH_DESKTOP");
    if (!expected || strncmp(expected, "PrivateBench", 12) ||
        !GetUserObjectInformationA(GetThreadDesktop(GetCurrentThreadId()), UOI_NAME, name, sizeof(name),
                                   nullptr) ||
        strcmp(name, expected))
        return 10;
    if (argc == 2 && !strcmp(argv[1], "fixture"))
        return fixture();
    if (argc == 3)
        return adapter(atoi(argv[1]), reinterpret_cast<HWND>(strtoull(argv[2], nullptr, 10)));
    return 11;
}
