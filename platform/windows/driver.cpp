#define _WIN32_WINNT 0x0A00
#define WINVER 0x0A00
#include <algorithm>
#include <functional>
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <ole2.h>
#include <uiautomation.h>
#include <wrl/client.h>
#include <atomic>
#include <memory>
#include <thread>
#include <vector>
#include <utility>
#include <cstring>
#include "md_driver.h"
#include "policy.hpp"

#if defined(MD_UIA_SUBTREE) && !defined(MD_UIA_CACHE)
#error MD_UIA_SUBTREE requires MD_UIA_CACHE
#endif
#if defined(MD_UIA_NO_AUTOFOCUS) && !defined(MD_UIA8)
#error MD_UIA_NO_AUTOFOCUS requires MD_UIA8
#endif

namespace {
using Microsoft::WRL::ComPtr;
// Choose once at build time. Never retry a failed operation on another client.
#ifdef MD_UIA8
using AutomationClient = CUIAutomation8;
#else
using AutomationClient = CUIAutomation;
#endif
using Element = ComPtr<IUIAutomationElement>;
using Condition = ComPtr<IUIAutomationCondition>;
constexpr auto unsafe = MD_REFUSED, error = MD_UNKNOWN;
void check(HRESULT hr) {
    if (hr == S_OK)
        return;
    if (hr == HRESULT(UIA_E_ELEMENTNOTAVAILABLE) || hr == HRESULT(UIA_E_ELEMENTNOTENABLED) ||
        hr == HRESULT(UIA_E_NOTSUPPORTED) || hr == E_NOINTERFACE || hr == E_ACCESSDENIED)
        throw unsafe;
    throw error;
}

struct Apartment {
    Apartment() {
        HRESULT hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        if (FAILED(hr))
            throw error;
    }
    ~Apartment() { CoUninitialize(); }
};

std::wstring decode(const char *s) {
    if (!s)
        throw unsafe;
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, -1, nullptr, 0);
    if (!n)
        throw unsafe;
    std::wstring result(n, L'\0');
    if (MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, -1, result.data(), n) != n)
        throw error;
    result.pop_back();
    return result;
}

struct Text {
    BSTR b = nullptr;
    ~Text() { SysFreeString(b); }
    bool equals(const std::wstring &s) const {
        return b && SysStringLen(b) == s.size() && s.compare(0, s.size(), b, s.size()) == 0;
    }
};

struct Scan {
    DWORD pid;
    const std::wstring &title;
    HWND found = nullptr;
    bool blocked = false;
    unsigned visible = 0;
    HWND popup = nullptr;
};

BOOL CALLBACK visit(HWND h, LPARAM context) {
    auto &scan = *reinterpret_cast<Scan *>(context);
    DWORD pid = 0;
    GetWindowThreadProcessId(h, &pid);
    if (scan.popup && h != scan.popup && IsWindowVisible(h) &&
        GetAncestor(h, GA_ROOTOWNER) == scan.popup)
        scan.blocked = true;
    if (pid != scan.pid || !IsWindowVisible(h))
        return TRUE;
    ++scan.visible;
    wchar_t cls[256]{};
    // Conservative even for modeless popups. A disabled owner may have a
    // blocking dialog in another process.
    if (!IsWindowEnabled(h) || GetWindow(h, GW_OWNER) || !GetClassNameW(h, cls, 256) ||
        wcscmp(cls, L"#32770") == 0)
        scan.blocked = true;
    wchar_t title[4098]{};
    int n = GetWindowTextW(h, title, 4098);
    if (n && scan.title == title) {
        if (scan.found)
            scan.blocked = true;
        scan.found = h;
    }
    return TRUE;
}

HWND locate(DWORD pid, const std::wstring &title) {
    Scan scan{pid, title};
    if (!EnumWindows(visit, reinterpret_cast<LPARAM>(&scan)))
        throw error;
    if (scan.blocked)
        throw unsafe;
    return scan.found;
}

template <class T> ComPtr<T> pattern(const Element &e, PATTERNID id) {
    ComPtr<T> result;
    check(e->GetCurrentPatternAs(id, IID_PPV_ARGS(result.GetAddressOf())));
    if (!result)
        throw unsafe;
    return result;
}

Condition property(IUIAutomation *api, PROPERTYID id, VARIANT value) {
    Condition c;
    check(api->CreatePropertyCondition(id, value, &c));
    if (!c)
        throw error;
    return c;
}

struct Handle {
    HANDLE h;
    explicit Handle(HANDLE value) : h(value) {
        if (!h)
            throw unsafe;
    }
    ~Handle() { CloseHandle(h); }
    Handle(const Handle &) = delete;
};
struct Event : Handle {
    Event() : Handle(CreateEventW(nullptr, FALSE, FALSE, nullptr)) {}
    void signal() { SetEvent(h); }
    void wait() {
        if (WaitForSingleObject(h, INFINITE) != WAIT_OBJECT_0)
            throw error;
    }
};
template <class F> int32_t protect(F f) noexcept {
    try {
        return f();
    } catch (md_result r) {
        return r;
    } catch (...) {
        return MD_UNKNOWN;
    }
}
thread_local md_session *watching;
void CALLBACK notify(HWINEVENTHOOK, DWORD, HWND, LONG, LONG, DWORD, DWORD);

struct Canvas {
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP bitmap = nullptr;
    HGDIOBJ previous = nullptr;
    void *pixels = nullptr;
    ~Canvas() {
        if (previous)
            SelectObject(dc, previous);
        if (bitmap)
            DeleteObject(bitmap);
        if (dc)
            DeleteDC(dc);
    }
    void allocate(int w, int h) {
        if (!dc)
            throw error;
        BITMAPINFO info{};
        info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
        info.bmiHeader.biWidth = w;
        info.bmiHeader.biHeight = -h;
        info.bmiHeader.biPlanes = 1;
        info.bmiHeader.biBitCount = 32;
        info.bmiHeader.biCompression = BI_RGB;
        bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &pixels, nullptr, 0);
        if (!bitmap || !pixels)
            throw error;
        previous = SelectObject(dc, bitmap);
        if (!previous)
            throw error;
    }
};
#ifdef MD_UIA_DELTA
// Element-only snapshot requests have no child links or values. Retain a
// fixed number on the MTA and invalidate the whole set on any WinEvent.
struct Targets {
    struct Hit {
        CONTROLTYPEID type;
        std::wstring name;
        Element element;
    };
    uint64_t generation = 0;
    std::vector<Hit> hits;

    void remember(CONTROLTYPEID type, BSTR name, const Element &element) {
        if ((type != UIA_EditControlTypeId && type != UIA_ButtonControlTypeId) ||
            !name || !SysStringLen(name) || SysStringLen(name) > 256)
            return;
        std::wstring key(name, SysStringLen(name));
        for (auto &hit : hits) {
            if (hit.type == type && hit.name == key) {
                hit.element.Reset(); // A duplicate in this observation stays ambiguous.
                return;
            }
        }
        if (hits.size() < 32)
            hits.push_back({type, std::move(key), element});
    }

    Element find(uint64_t expected, CONTROLTYPEID type, const std::wstring &name) const {
        if (generation == expected)
            for (const auto &hit : hits)
                if (hit.type == type && hit.name == name) {
                    if (!hit.element)
                        throw unsafe;
                    return hit.element;
                }
        return {};
    }
};
#endif
struct Hook {
    HWINEVENTHOOK hook;
    Hook(DWORD low, DWORD high, DWORD pid)
        : hook(SetWinEventHook(low, high, nullptr, notify, pid, 0, WINEVENT_OUTOFCONTEXT)) {
        if (!hook)
            throw MD_UNSUPPORTED;
    }
    ~Hook() { UnhookWinEvent(hook); }
};
} // namespace

struct md_session {
    DWORD pid;
    std::wstring title;
    uint32_t flags;
    Handle process;
    HWND hwnd = nullptr;
    DWORD tid = 0;
    std::atomic<bool> cancelled{false}, dead{false}, stop{false};
    std::atomic<uint64_t> generation{1};
    Event changed, finish, work, done, initialized;
    std::thread listener, worker;
    std::function<int32_t()> job;
    int32_t result = MD_UNKNOWN;
    ComPtr<IUIAutomation> api;
#ifdef MD_UIA_DELTA
    Targets targets;
#endif
    std::unique_ptr<Canvas> canvas;
    SIZE allocation{}, lastFrame{};
    md_session(DWORD p, std::wstring t, uint32_t f)
        : pid(p), title(std::move(t)), flags(f), process(OpenProcess(SYNCHRONIZE, FALSE, p)) {}
    ~md_session() {
        stop = true;
        work.signal();
        finish.signal();
        if (worker.joinable())
            worker.join();
        if (listener.joinable())
            listener.join();
    }
    void change() {
        ++generation;
        changed.signal();
    }
    void alive() {
        if (cancelled)
            throw MD_CANCELLED;
        DWORD owner = 0;
        if (dead || WaitForSingleObject(process.h, 0) != WAIT_TIMEOUT ||
            GetWindowThreadProcessId(hwnd, &owner) != tid || owner != pid)
            throw MD_STALE;
    }
    void validate(uint64_t expected = 0) {
        alive();
        if (locate(pid, title) != hwnd || IsIconic(hwnd))
            throw MD_STALE;
        alive();
        if (expected && generation != expected)
            throw MD_STALE;
    }
    // Out-of-context hooks need a message pump independent of blocking UIA calls.
    void watch() {
        watching = this;
        bool ready = false;
        auto status = protect([&] {
            Hook objects(EVENT_OBJECT_CREATE, EVENT_OBJECT_LIVEREGIONCHANGED, pid);
            Hook system(EVENT_SYSTEM_ALERT, EVENT_SYSTEM_MINIMIZEEND, pid);
            Hook foreground(EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, 0);
            // Install before binding so destruction during startup cannot go unnoticed.
            hwnd = locate(pid, title);
            if (!hwnd)
                throw MD_UNMET;
            tid = GetWindowThreadProcessId(hwnd, nullptr);
            validate();
            ready = true;
            result = MD_OK;
            initialized.signal();
            for (;;) {
                DWORD r = MsgWaitForMultipleObjects(1, &finish.h, FALSE, INFINITE, QS_ALLINPUT);
                if (r == WAIT_OBJECT_0)
                    return MD_OK;
                if (r != WAIT_OBJECT_0 + 1)
                    throw error;
                MSG msg{};
                while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
                    if (stop)
                        return MD_OK;
                    TranslateMessage(&msg);
                    DispatchMessageW(&msg);
                }
            }
        });
        if (status != MD_OK) {
            dead = true;
            change();
            if (!ready) {
                result = status;
                initialized.signal();
            }
        }
    }

    // Only the worker owns COM objects and the DIB. The caller waits while arguments are borrowed.
    void start() {
        listener = std::thread([this] { watch(); });
        initialized.wait();
        if (result != MD_OK)
            throw md_result(result);
        worker = std::thread([this] {
            auto status = protect([&] {
                Apartment apartment;
                if (!SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2))
                    throw MD_UNSUPPORTED;
                result = MD_OK;
                initialized.signal();
                for (;;) {
                    work.wait();
                    if (stop)
                        break;
                    result = protect([&] {
                        alive();
                        return job();
                    });
                    done.signal();
                }
#ifdef MD_UIA_DELTA
                targets = {};
#endif
                canvas.reset();
                api.Reset();
                return MD_OK;
            });
            if (status != MD_OK) {
                result = status;
                initialized.signal();
            }
        });
        initialized.wait();
        if (result != MD_OK)
            throw md_result(result);
    }
    IUIAutomation *automation() {
        if (!api) {
            ComPtr<IUIAutomation> client;
            check(CoCreateInstance(__uuidof(AutomationClient), nullptr, CLSCTX_INPROC_SERVER,
                                   IID_PPV_ARGS(client.GetAddressOf())));
            if (!client)
                throw MD_UNSUPPORTED;
#ifdef MD_UIA_NO_AUTOFOCUS
            // Let the provider handle focus. Publish only a fully configured client.
            ComPtr<IUIAutomation2> settings;
            check(client.As(&settings));
            check(settings->put_AutoSetFocus(FALSE));
#endif
            api = std::move(client);
        }
        return api.Get();
    }
};
namespace {
void CALLBACK notify(HWINEVENTHOOK, DWORD event, HWND h, LONG object, LONG child, DWORD, DWORD) {
    auto &s = *watching;
    if (event == EVENT_OBJECT_DESTROY && h && h == s.hwnd && object == OBJID_WINDOW &&
        child == CHILDID_SELF)
        s.dead = true;
    if (event == EVENT_SYSTEM_FOREGROUND || !h || h == s.hwnd || IsChild(s.hwnd, h) ||
        GetAncestor(h, GA_ROOTOWNER) == s.hwnd || !GetParent(h))
        s.change();
}
template <class F> int32_t run(md_session *s, F f) {
    if (!s)
        return unsafe;
    return protect([&] {
        s->job = f;
        s->work.signal();
        s->done.wait();
        s->job = nullptr;
        return s->result;
    });
}
} // namespace
int32_t md_open(int32_t pid, const char *title, uint32_t flags, md_session **out) {
    if (!out)
        return unsafe;
    *out = nullptr;
    return protect([&] {
        if (pid <= 0 || DWORD(pid) == GetCurrentProcessId() || (flags & ~MD_ALLOW_FOREGROUND))
            throw unsafe;
        auto t = decode(title);
        if (t.empty() || t.size() > 4096)
            throw unsafe;
        auto s = std::make_unique<md_session>(pid, std::move(t), flags);
        s->start();
        *out = s.release();
        return MD_OK;
    });
}
void md_close(md_session *s) { delete s; }
void md_cancel(md_session *s) {
    if (s) {
        s->cancelled = true;
        s->changed.signal();
    }
}
int32_t md_wait(md_session *s, uint64_t after, uint32_t timeout, uint64_t *generation) {
    if (!s || !generation)
        return unsafe;
    return protect([&] {
        ULONGLONG start = GetTickCount64();
        HANDLE events[] = {s->changed.h, s->process.h};
        for (;;) {
            s->alive();
            uint64_t g = s->generation;
            if (g > after) {
                *generation = g;
                return MD_OK;
            }
            auto elapsed = GetTickCount64() - start;
            if (elapsed >= timeout)
                return MD_TIMEOUT;
            if (WaitForMultipleObjects(2, events, FALSE,
                                       DWORD(std::min<ULONGLONG>(timeout - elapsed, INFINITE - 1))) ==
                WAIT_FAILED)
                throw error;
        }
    });
}
namespace {
struct Query {
    int pid;
    HWND hwnd;
    const std::wstring &name;
    CONTROLTYPEID type;
    IUIAutomation *api;
    Condition selectorOrModal;
    ComPtr<IUIAutomationCacheRequest> request;

#if defined(MD_UIA_CACHE) && !defined(MD_UIA_SUBTREE)
    ComPtr<IUIAutomationCacheRequest> rootRequest{};
#endif

    // Win32 exposes some borderless windows as panes without WindowPattern.
    // Permit only a single nonactivating native surface with no modal indicators.
    void requireStandalonePopup(const Element &root) const {
        UIA_HWND native{};
        CONTROLTYPEID kind{};
        BOOL enabled = FALSE, hidden = TRUE;
        check(root->get_CurrentNativeWindowHandle(&native));
        check(root->get_CurrentControlType(&kind));
        check(root->get_CurrentIsEnabled(&enabled));
        check(root->get_CurrentIsOffscreen(&hidden));
        // UIA can default unsupported properties. Treat these as vetoes only.
        auto requireFalse = [&](PROPERTYID id) {
            VARIANT value{};
            check(root->GetCurrentPropertyValue(id, &value));
            bool clear = value.vt == VT_BOOL && value.boolVal == VARIANT_FALSE;
            VariantClear(&value);
            if (!clear)
                throw unsafe;
        };
        requireFalse(UIA_IsWindowPatternAvailablePropertyId);
        requireFalse(UIA_WindowIsModalPropertyId);
        VARIANT interaction{};
        check(root->GetCurrentPropertyValue(UIA_WindowWindowInteractionStatePropertyId, &interaction));
        bool available = interaction.vt == VT_I4 &&
                         (interaction.lVal == WindowInteractionState_Running ||
                          interaction.lVal == WindowInteractionState_ReadyForUserInteraction);
        VariantClear(&interaction);
        DWORD thread = GetWindowThreadProcessId(hwnd, nullptr);
        GUITHREADINFO gui{};
        gui.cbSize = sizeof(gui);
        const std::wstring empty;
        Scan scan{DWORD(pid), empty};
        scan.popup = hwnd;
        DWORD style = DWORD(GetWindowLongPtrW(hwnd, GWL_STYLE));
        DWORD extended = DWORD(GetWindowLongPtrW(hwnd, GWL_EXSTYLE));
        if (native != hwnd || kind != UIA_PaneControlTypeId || !enabled || hidden || !available ||
            (style & (WS_POPUP | WS_CHILD | WS_CAPTION)) != WS_POPUP ||
            !(extended & WS_EX_NOACTIVATE) || (extended & WS_EX_DLGMODALFRAME) ||
            GetAncestor(hwnd, GA_ROOTOWNER) != hwnd || GetLastActivePopup(hwnd) != hwnd ||
            IsHungAppWindow(hwnd) || !thread || !GetGUIThreadInfo(thread, &gui) ||
            gui.flags || gui.hwndCapture ||
            !EnumWindows(visit, reinterpret_cast<LPARAM>(&scan)) || scan.blocked || scan.visible != 1)
            throw unsafe;
    }

    Element resolve() const {
        Element root;
#ifdef MD_UIA_SUBTREE
        check(api->ElementFromHandleBuildCache(hwnd, request.Get(), &root));
        UIA_HWND native{};
        if (!root)
            throw unsafe;
        check(root->get_CachedNativeWindowHandle(&native));
        if (native != hwnd)
            throw unsafe;
#elif defined(MD_UIA_CACHE)
        check(api->ElementFromHandleBuildCache(hwnd, rootRequest.Get(), &root));
#else
        check(api->ElementFromHandle(hwnd, &root));
#endif
        if (!root)
            throw unsafe;
        int owner = 0;
#ifdef MD_UIA_CACHE
        check(root->get_CachedProcessId(&owner));
#else
        check(root->get_CurrentProcessId(&owner));
#endif
        if (owner != pid)
            throw unsafe;
        ComPtr<IUIAutomationWindowPattern> window;
#ifdef MD_UIA_CACHE
        check(root->GetCachedPatternAs(UIA_WindowPatternId, IID_PPV_ARGS(window.GetAddressOf())));
#else
        check(root->GetCurrentPatternAs(UIA_WindowPatternId, IID_PPV_ARGS(window.GetAddressOf())));
#endif
        if (window) {
            BOOL isModal = FALSE;
            WindowInteractionState state{};
#ifdef MD_UIA_CACHE
            check(window->get_CachedIsModal(&isModal));
            check(window->get_CachedWindowInteractionState(&state));
#else
            check(window->get_CurrentIsModal(&isModal));
            check(window->get_CurrentWindowInteractionState(&state));
#endif
            if (isModal || (state != WindowInteractionState_Running &&
                            state != WindowInteractionState_ReadyForUserInteraction))
                throw unsafe;
        } else {
            requireStandalonePopup(root);
        }
        // Enumerate once per resolution. A second match of either kind is unsafe.
        // Check the sole hit too, since it can itself be modal or match both conditions.
        ComPtr<IUIAutomationElementArray> matches;
#ifdef MD_UIA_SUBTREE
        // The filter promotes matches through nonmatching ancestors. A match
        // below another match stays nested, so inspect the sole hit as well.
        check(root->GetCachedChildren(&matches));
        if (!matches)
            return {};
#else
        check(root->FindAllBuildCache(TreeScope_Descendants, selectorOrModal.Get(), request.Get(),
                                      &matches));
        if (!matches)
            throw error;
#endif
        int count = 0;
        check(matches->get_Length(&count));
        if (count == 0)
            return {};
        if (count != 1)
            throw unsafe;
        Element e;
        check(matches->GetElement(0, &e));
        if (!e)
            throw unsafe;
#ifdef MD_UIA_SUBTREE
        ComPtr<IUIAutomationElementArray> nested;
        check(e->GetCachedChildren(&nested));
        if (nested) {
            check(nested->get_Length(&count));
            if (count != 0)
                throw unsafe;
        }
#endif
        VARIANT modal{};
        check(e->GetCachedPropertyValue(UIA_WindowIsModalPropertyId, &modal));
        bool clear = modal.vt == VT_BOOL && modal.boolVal == VARIANT_FALSE;
        VariantClear(&modal);
        if (!clear)
            throw unsafe;
        Text current;
        CONTROLTYPEID actual{};
        BOOL password = FALSE;
#ifdef MD_UIA_CACHE
        check(e->get_CachedProcessId(&owner));
        check(e->get_CachedControlType(&actual));
        check(e->get_CachedName(&current.b));
        check(e->get_CachedIsPassword(&password));
#else
        check(e->get_CurrentProcessId(&owner));
        check(e->get_CurrentControlType(&actual));
        check(e->get_CurrentName(&current.b));
        check(e->get_CurrentIsPassword(&password));
#endif
        if (owner != pid || type != actual || !current.equals(name) || password)
            throw unsafe;
        return e;
    }

    void revalidate(const Element &original) const {
        Element now = resolve();
        if (!now)
            throw unsafe;
        BOOL same = FALSE, enabled = FALSE;
        check(api->CompareElements(original.Get(), now.Get(), &same));
        check(original->get_CurrentIsEnabled(&enabled));
        BOOL offscreen = TRUE;
        check(original->get_CurrentIsOffscreen(&offscreen));
        if (!same || !enabled || offscreen)
            throw unsafe;
    }
};
struct Role {
    const char *name;
    CONTROLTYPEID type;
};
constexpr Role roles[] = {
    {"button", UIA_ButtonControlTypeId},     {"textbox", UIA_EditControlTypeId},
    {"label", UIA_TextControlTypeId},        {"checkbox", UIA_CheckBoxControlTypeId},
    {"link", UIA_HyperlinkControlTypeId},    {"combobox", UIA_ComboBoxControlTypeId},
    {"list", UIA_ListControlTypeId},         {"listitem", UIA_ListItemControlTypeId},
    {"menuitem", UIA_MenuItemControlTypeId}, {"radio", UIA_RadioButtonControlTypeId},
    {"tab", UIA_TabItemControlTypeId},       {"document", UIA_DocumentControlTypeId}};
md_result query(md_session &s, uint64_t generation, int op, const char *role, const char *name,
                const char *data) {
    bool send = op != 0;
    if (!role)
        throw unsafe;
    auto target = decode(name);
    if (target.empty())
        throw unsafe;
    CONTROLTYPEID type = 0;
    for (auto r : roles)
        if (!strcmp(role, r.name))
            type = r.type;
    if (!type || (op == MD_SET && type != UIA_EditControlTypeId) ||
        (op == MD_PRESS && type != UIA_ButtonControlTypeId))
        throw MD_UNSUPPORTED;
    if (op == MD_SET && !data)
        throw unsafe;
    auto value = data ? decode(data) : std::wstring{};
    auto api = s.automation();
    auto hwnd = s.hwnd;

    int pid = int(s.pid);
    VARIANT v{};
    v.vt = VT_I4;
    v.lVal = type;
    auto kind = property(api, UIA_ControlTypePropertyId, v);
    Text key{SysAllocString(target.c_str())};
    if (!key.b)
        throw error;
    v.vt = VT_BSTR;
    v.bstrVal = key.b;
    auto named = property(api, UIA_NamePropertyId, v);
    v.vt = VT_BOOL;
    v.boolVal = VARIANT_TRUE;
    auto modal = property(api, UIA_WindowIsModalPropertyId, v);
    Condition selector;
    check(api->CreateAndCondition(kind.Get(), named.Get(), &selector));
    if (!selector)
        throw error;
    Query q{pid, hwnd, target, type, api, {}, {}};
    check(api->CreateOrCondition(modal.Get(), selector.Get(), &q.selectorOrModal));
    check(api->CreateCacheRequest(&q.request));
    if (!q.selectorOrModal || !q.request)
        throw error;
    check(q.request->AddProperty(UIA_WindowIsModalPropertyId));
#ifdef MD_UIA_CACHE
    for (auto id : {UIA_ProcessIdPropertyId, UIA_ControlTypePropertyId, UIA_NamePropertyId,
                    UIA_IsPasswordPropertyId})
        check(q.request->AddProperty(id));
#ifdef MD_UIA_SUBTREE
    check(q.request->put_TreeScope(TreeScope_Subtree));
    check(q.request->put_TreeFilter(q.selectorOrModal.Get()));
    check(q.request->AddProperty(UIA_NativeWindowHandlePropertyId));
    auto root = q.request.Get();
#else
    check(api->CreateCacheRequest(&q.rootRequest));
    if (!q.rootRequest)
        throw error;
    check(q.rootRequest->AddProperty(UIA_ProcessIdPropertyId));
    check(q.rootRequest->AddProperty(UIA_WindowIsModalPropertyId));
    auto root = q.rootRequest.Get();
#endif
    check(root->AddPattern(UIA_WindowPatternId));
    check(root->AddProperty(UIA_WindowWindowInteractionStatePropertyId));
#endif
#ifdef MD_UIA_DELTA
    // A hint only selects where to acquire the pattern. Never infer
    // uniqueness, modal state or the outcome of a probe from event silence.
    auto e = send ? s.targets.find(generation, type, target) : Element{};
    if (e) {
        int owner = 0;
        CONTROLTYPEID actual{};
        Text current;
        BOOL password = TRUE;
        check(e->get_CurrentProcessId(&owner));
        check(e->get_CurrentControlType(&actual));
        check(e->get_CurrentName(&current.b));
        check(e->get_CurrentIsPassword(&password));
        if (owner != pid || type != actual || !current.equals(target) || password)
            throw unsafe;
    } else {
        e = q.resolve();
    }
#else
    Element e = q.resolve();
#endif
    s.validate(generation);
    if (!e)
        return send ? unsafe : MD_UNMET;
    if (!send && !data)
        return MD_OK;
    if (type == UIA_EditControlTypeId) {
        auto edit = pattern<IUIAutomationValuePattern>(e, UIA_ValuePatternId);
        if (!send) {
            Text actual;
            check(edit->get_CurrentValue(&actual.b));
            BOOL password = TRUE;
            check(e->get_CurrentIsPassword(&password));
            if (password)
                throw unsafe;
            s.validate();
            return actual.equals(value) ? MD_OK : MD_UNMET;
        }
        BOOL locked = TRUE;
        check(edit->get_CurrentIsReadOnly(&locked));
        if (locked)
            throw unsafe;
        Text replacement{SysAllocString(value.c_str())};
        if (!replacement.b)
            throw error;
        q.revalidate(e);
        s.validate(generation);
        // After dispatch even a failed HRESULT may have had an effect.
        return edit->SetValue(replacement.b) == S_OK ? MD_OK : error;
    }
    if (!send)
        return target == value ? MD_OK : MD_UNMET;
    auto button = pattern<IUIAutomationInvokePattern>(e, UIA_InvokePatternId);
    q.revalidate(e);
    s.validate(generation);
    return button->Invoke() == S_OK ? MD_OK : error;
}
std::string utf8(BSTR b) {
    UINT n = SysStringLen(b);
    if (!n)
        return {};
    if (n > 65536)
        throw MD_UNSUPPORTED;
    int size = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, b, n, nullptr, 0, nullptr, nullptr);
    if (!size)
        throw error;
    std::string result(size, ' ');
    if (!WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, b, n, result.data(), size, nullptr, nullptr))
        throw error;
    return result;
}
std::string snapshot(md_session &s) {
#ifdef MD_UIA_DELTA
    s.targets = {};
    Targets observed;
    observed.generation = s.generation.load();
#endif
    auto api = s.automation();
    Element root;
    check(api->ElementFromHandle(s.hwnd, &root));
    if (!root)
        throw unsafe;
    int rootPid = 0;
    check(root->get_CurrentProcessId(&rootPid));
    if (DWORD(rootPid) != s.pid)
        throw unsafe;
    ComPtr<IUIAutomationCacheRequest> request;
    check(api->CreateCacheRequest(&request));
    if (!request)
        throw error;
    for (auto id : {UIA_ControlTypePropertyId, UIA_NamePropertyId, UIA_ProcessIdPropertyId,
                    UIA_IsPasswordPropertyId})
        check(request->AddProperty(id));
    Condition all;
    check(api->get_ControlViewCondition(&all));
    if (!all)
        throw error;
    ComPtr<IUIAutomationElementArray> nodes;
    check(root->FindAllBuildCache(TreeScope_Descendants, all.Get(), request.Get(), &nodes));
    if (!nodes)
        throw error;
    int count = 0;
    check(nodes->get_Length(&count));
    if (count < 0 || count > 4096)
        throw MD_UNSUPPORTED;
    std::string doc = "[";
    for (int i = 0; i < count; ++i) {
        s.alive();
        Element e;
        check(nodes->GetElement(i, &e));
        if (!e)
            throw error;
        int owner = 0, type = 0;
        BOOL password = TRUE;
        check(e->get_CachedProcessId(&owner));
        check(e->get_CachedIsPassword(&password));
        if (DWORD(owner) != s.pid || password)
            continue;
        check(e->get_CachedControlType(&type));
        const char *role = nullptr;
        for (auto r : roles)
            if (r.type == type)
                role = r.name;
        if (!role)
            continue;
        Text name;
        check(e->get_CachedName(&name.b));
#ifdef MD_UIA_DELTA
        observed.remember(type, name.b, e);
#endif
        if (doc.size() > 1)
            doc += ',';
        doc += "{\"role\":\"";
        doc += role;
        doc += "\",\"name\":" + policy::quote(utf8(name.b));
        if (type == UIA_EditControlTypeId) {
            ComPtr<IUIAutomationValuePattern> value;
            if (e->GetCurrentPatternAs(UIA_ValuePatternId, IID_PPV_ARGS(value.GetAddressOf())) == S_OK &&
                value) {
                check(e->get_CurrentIsPassword(&password));
                if (password)
                    throw unsafe;
                Text text;
                check(value->get_CurrentValue(&text.b));
                check(e->get_CurrentIsPassword(&password));
                if (password)
                    throw unsafe;
                doc += ",\"value\":" + policy::quote(utf8(text.b));
            }
        }
        doc += '}';
        if (doc.size() >= 4 * 1024 * 1024)
            throw MD_UNSUPPORTED;
    }
#ifdef MD_UIA_DELTA
    if (observed.generation == s.generation)
        s.targets = std::move(observed);
#endif
    return doc + ']';
}
} // namespace
int32_t md_probe(md_session *s, const char *role, const char *name, const char *expected) {
    return run(s, [&] {
        s->validate();
        return query(*s, 0, 0, role, name, expected);
    });
}
int32_t md_tree(md_session *s, char *out, uint32_t capacity, uint32_t *used) {
    if (!used)
        return unsafe;
    *used = 0;
    return run(s, [&] {
        s->validate();
        auto doc = snapshot(*s);
        s->validate();
        *used = uint32_t(doc.size());
        if (!out || capacity < *used)
            return MD_UNMET;
        memcpy(out, doc.data(), *used);
        return MD_OK;
    });
}
namespace {
RECT bounds(HWND h) {
    RECT r{};
    if (!GetWindowRect(h, &r))
        throw MD_STALE;
    if (!policy::dimensions(int64_t(r.right) - r.left, int64_t(r.bottom) - r.top))
        throw MD_UNSUPPORTED;
    return r;
}
void sameBounds(HWND h, const RECT &r) {
    auto now = bounds(h);
    if (!EqualRect(&r, &now))
        throw MD_STALE;
}

} // namespace
int32_t md_frame(md_session *s, uint8_t *out, uint32_t capacity, uint32_t *width, uint32_t *height) {
    if (!width || !height)
        return unsafe;
    *width = *height = 0;
    return run(s, [&] {
        s->validate();
        RECT r = bounds(s->hwnd);
        auto w = r.right - r.left, h = r.bottom - r.top;
        *width = w;
        *height = h;
        uint32_t bytes = uint32_t(w * h) * 4;
        if (!out || capacity < bytes)
            return MD_UNMET;
        if (!s->canvas || w != s->allocation.cx || h != s->allocation.cy) {
            auto fresh = std::make_unique<Canvas>();
            fresh->allocate(w, h);
            s->canvas = std::move(fresh);
            s->allocation = {w, h};
        }
        auto &canvas = *s->canvas;
        // A provider can draw only part of the window. Never expose a previous frame.
        memset(canvas.pixels, 0, bytes);
        s->validate();
        auto rendered = PrintWindow(s->hwnd, canvas.dc, PW_RENDERFULLCONTENT);
        if (!GdiFlush() || !rendered)
            throw MD_UNSUPPORTED;
        auto data = static_cast<uint32_t *>(canvas.pixels);
        // Fail closed on blank output from composited or protected windows.
        uint32_t first = data[0] & 0xffffff;
        bool painted = false;
        for (uint32_t i = 0; i < bytes / 4; ++i) {
            painted |= (data[i] & 0xffffff) != first;
            data[i] |= 0xff000000;
        }
        if (!painted)
            throw MD_UNSUPPORTED;
        sameBounds(s->hwnd, r);
        s->validate();
        memcpy(out, data, bytes);
        s->lastFrame = {w, h};
        return MD_OK;
    });
}

namespace {
using Batch = std::vector<INPUT>;
void key(Batch &b, WORD vk, WORD scan, DWORD flags) {
    INPUT i{};
    i.type = INPUT_KEYBOARD;
    i.ki.wVk = vk;
    i.ki.wScan = scan;
    i.ki.dwFlags = flags;
    b.push_back(i);
}
void keyboard(Batch &b, int op, const char *value) {
    auto v = decode(value);
    if (v.empty() || v.size() > 1024)
        throw unsafe;
    if (op == MD_TEXT) {
        for (auto c : v) {
            if (c < 32 || c == 127)
                throw MD_UNSUPPORTED;
            key(b, 0, c, KEYEVENTF_UNICODE);
            key(b, 0, c, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP);
        }
        return;
    }
    std::vector<WORD> modifiers;
    for (auto pos = v.find('+'); pos != v.npos; pos = v.find('+')) {
        auto token = v.substr(0, pos);
        v.erase(0, pos + 1);
        WORD k = token == L"Control" ? VK_CONTROL
                 : token == L"Shift" ? VK_SHIFT
                 : token == L"Alt"   ? VK_MENU
                                     : 0;
        if (!k || std::find(modifiers.begin(), modifiers.end(), k) != modifiers.end())
            throw MD_UNSUPPORTED;
        modifiers.push_back(k);
    }
    WORD vk = 0;
    DWORD ext = 0;
    if (v.size() == 1 && ((v[0] >= L'A' && v[0] <= L'Z') || (v[0] >= L'0' && v[0] <= L'9')))
        vk = v[0];
    const std::pair<const wchar_t *, WORD> named[] = {
        {L"Enter", VK_RETURN}, {L"Tab", VK_TAB},       {L"Escape", VK_ESCAPE}, {L"Backspace", VK_BACK},
        {L"Space", VK_SPACE},  {L"Delete", VK_DELETE}, {L"Home", VK_HOME},     {L"End", VK_END},
        {L"Left", VK_LEFT},    {L"Right", VK_RIGHT},   {L"Up", VK_UP},         {L"Down", VK_DOWN},
        {L"PageUp", VK_PRIOR}, {L"PageDown", VK_NEXT}};
    for (auto entry : named)
        if (v == entry.first)
            vk = entry.second;
    bool alt = std::find(modifiers.begin(), modifiers.end(), VK_MENU) != modifiers.end();
    if (!vk || (alt && (vk == VK_TAB || vk == VK_SPACE || vk == VK_ESCAPE || vk == VK_DELETE)) ||
        (vk == VK_ESCAPE && !modifiers.empty()))
        throw MD_UNSUPPORTED;
    if ((vk >= VK_PRIOR && vk <= VK_DOWN) || vk == VK_DELETE)
        ext = KEYEVENTF_EXTENDEDKEY;
    for (auto k : modifiers)
        key(b, k, 0, 0);
    key(b, vk, 0, ext);
    key(b, vk, 0, ext | KEYEVENTF_KEYUP);
    for (auto i = modifiers.rbegin(); i != modifiers.rend(); ++i)
        key(b, *i, 0, KEYEVENTF_KEYUP);
}
void mouse(Batch &b, DWORD flags, int data = 0, int x = 0, int y = 0) {
    INPUT i{};
    i.type = INPUT_MOUSE;
    i.mi.dwFlags = flags;
    i.mi.mouseData = DWORD(data);
    i.mi.dx = x;
    i.mi.dy = y;
    b.push_back(i);
}
bool belongs(md_session &s, HWND h) {
    DWORD pid = 0;
    return h && GetAncestor(h, GA_ROOT) == s.hwnd && GetWindowThreadProcessId(h, &pid) && pid == s.pid;
}
void point(md_session &s, Batch &b, const RECT &r, int x, int y) {
    if (x < 0 || y < 0 || x >= r.right - r.left || y >= r.bottom - r.top)
        throw unsafe;
    POINT p{r.left + x, r.top + y};
    RECT clip{}, client{};
    if (!GetClipCursor(&clip) || !PtInRect(&clip, p) || !GetClientRect(s.hwnd, &client))
        throw unsafe;
    POINT local = p;
    if (!ScreenToClient(s.hwnd, &local) || !PtInRect(&client, local) || !belongs(s, WindowFromPoint(p)))
        throw unsafe;
    int dx = policy::absolute(int64_t(p.x) - GetSystemMetrics(SM_XVIRTUALSCREEN),
                              GetSystemMetrics(SM_CXVIRTUALSCREEN));
    int dy = policy::absolute(int64_t(p.y) - GetSystemMetrics(SM_YVIRTUALSCREEN),
                              GetSystemMetrics(SM_CYVIRTUALSCREEN));
    if (dx < 0 || dy < 0)
        throw unsafe;
    mouse(b,
          MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK |
              MOUSEEVENTF_MOVE_NOCOALESCE,
          0, dx, dy);
}
void pointer(md_session &s, Batch &b, const RECT &r, int op, int x, int y, int x2, int y2) {
    point(s, b, r, x, y);
    if (op == MD_MOVE)
        return;
    if (op == MD_SCROLL) {
        if (!policy::scroll(x2) || !policy::scroll(y2) || (!x2 && !y2))
            throw unsafe;
        if (x2)
            mouse(b, MOUSEEVENTF_HWHEEL, x2 * WHEEL_DELTA);
        if (y2)
            mouse(b, MOUSEEVENTF_WHEEL, -y2 * WHEEL_DELTA);
        return;
    }
    if (GetSystemMetrics(SM_SWAPBUTTON))
        throw MD_UNSUPPORTED;
    mouse(b, MOUSEEVENTF_LEFTDOWN);
    if (op == MD_DRAG) {
        constexpr int steps = 16;
        for (int i = 1; i <= steps; i++)
            point(s, b, r, int(x + (int64_t(x2) - x) * i / steps),
                  int(y + (int64_t(y2) - y) * i / steps));
    }
    mouse(b, MOUSEEVENTF_LEFTUP);
}
HWND focus(md_session &s, bool keyboardInput) {
    GUITHREADINFO g{};
    g.cbSize = sizeof(g);
    if (!GetGUIThreadInfo(0, &g) || g.hwndActive != s.hwnd || g.hwndCapture ||
        (g.flags & (GUI_INMENUMODE | GUI_INMOVESIZE | GUI_POPUPMENUMODE | GUI_SYSTEMMENUMODE)))
        throw unsafe;
    if (keyboardInput &&
        (!belongs(s, g.hwndFocus) || !IsWindowEnabled(g.hwndFocus) || !IsWindowVisible(g.hwndFocus)))
        throw unsafe;
    if (keyboardInput) {
        wchar_t cls[256]{};
        if (!GetClassNameW(g.hwndFocus, cls, 256))
            throw unsafe;
        if ((!_wcsicmp(cls, L"Edit") || !_wcsnicmp(cls, L"RichEdit", 8)) &&
            (GetWindowLongPtrW(g.hwndFocus, GWL_STYLE) & ES_PASSWORD))
            throw unsafe;
    }
    if (GetForegroundWindow() != s.hwnd)
        throw unsafe;
    return g.hwndFocus;
}
} // namespace
int32_t md_send(md_session *s, uint64_t generation, int32_t op, const char *role, const char *name,
                const char *value, int32_t x, int32_t y, int32_t x2, int32_t y2) {
    return run(s, [&] {
        if (!generation)
            throw MD_STALE;
        s->validate(generation);
        if (op == MD_PRESS || op == MD_SET)
            return query(*s, generation, op, role, name, value);
        if (op < MD_CLICK || op > MD_MOVE)
            throw MD_UNSUPPORTED;
        if (!(s->flags & MD_ALLOW_FOREGROUND))
            throw unsafe;
        bool keys = op == MD_TEXT || op == MD_KEY;
        auto target = focus(*s, keys);
        RECT r = bounds(s->hwnd);
        Batch batch;
        if (keys)
            keyboard(batch, op, value);
        else {
            if (s->lastFrame.cx &&
                (s->lastFrame.cx != r.right - r.left || s->lastFrame.cy != r.bottom - r.top))
                throw MD_STALE;
            pointer(*s, batch, r, op, x, y, x2, y2);
        }
        s->validate(generation);
        sameBounds(s->hwnd, r);
        for (int k : {VK_CONTROL, VK_SHIFT, VK_MENU, VK_LWIN, VK_RWIN, VK_LBUTTON, VK_RBUTTON,
                      VK_MBUTTON, VK_XBUTTON1, VK_XBUTTON2})
            if (GetAsyncKeyState(k) & 0x8000)
                throw unsafe;
        if (focus(*s, keys) != target)
            throw MD_STALE;
        s->alive();
        if (s->generation != generation)
            throw MD_STALE;
        auto n = UINT(batch.size());
        return SendInput(n, batch.data(), sizeof(INPUT)) == n ? MD_OK : MD_UNKNOWN;
    });
}
