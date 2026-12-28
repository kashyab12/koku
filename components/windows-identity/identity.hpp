#pragma once
#include <windows.h>
#include <array>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace koku::windows {
class discovery {
    struct generation {};
public:
    class token {
        friend class discovery;
        std::weak_ptr<generation> issued;
        HWND window;
        token(const std::shared_ptr<generation>& key, HWND h) : issued(key), window(h) {}
    public:
        HWND handle() const { return window; }
    };
    struct row {
        token id;
        std::wstring caption;
    };
    using snapshot = std::vector<row>;

    discovery() = default;
    discovery(const discovery&) = delete;
    discovery& operator=(const discovery&) = delete;
    ~discovery() { close(); }

    // Own a reference to each host-authorized kernel object, not just its number.
    bool open(HANDLE process, HANDLE thread) {
        if (active || hook) return false;
        if (!copy(process, app) || !copy(thread, ui)) {
            close();
            return false;
        }
        pid = GetProcessId(app);
        tid = GetThreadId(ui);
        if (!pid || pid == GetCurrentProcessId() || !tid ||
            GetProcessIdOfThread(ui) != pid || !alive()) {
            close();
            return false;
        }
        hook = SetWinEventHook(EVENT_OBJECT_CREATE, EVENT_OBJECT_DESTROY, nullptr,
                               changed, pid, tid, WINEVENT_OUTOFCONTEXT);
        if (!hook) {
            close();
            return false;
        }
        active = this;
        return true;
    }

    void close() {
        current.reset();
        if (active == this) active = nullptr;
        if (hook) UnhookWinEvent(hook);
        if (ui) CloseHandle(ui);
        if (app) CloseHandle(app);
        hook = nullptr;
        ui = app = nullptr;
    }

    std::optional<snapshot> scan() {
        current.reset();
        if (active != this || !alive()) return {};
        auto key = std::make_shared<generation>();
        current = key;
        candidates list;
        if (!EnumThreadWindows(tid, collect, reinterpret_cast<LPARAM>(&list)) || current != key) {
            current.reset();
            return {};
        }
        snapshot rows;
        for (size_t i = 0; i < list.count; ++i) {
            HWND h = list.items[i];
            if (!matches(h)) {
                current.reset();
                return {};
            }
            // Foreign process only. The caption is presentation, never authority.
            wchar_t text[4098]{};
            SetLastError(ERROR_SUCCESS);
            int n = GetWindowTextW(h, text, 4098);
            if ((!n && GetLastError()) || n > 4096 || !matches(h) || current != key) {
                current.reset();
                return {};
            }
            rows.push_back({token(key, h), std::wstring(text, n)});
        }
        if (current != key || !alive()) {
            current.reset();
            return {};
        }
        return rows;
    }

    // A failed live check retires the whole snapshot. Never retarget by caption.
    bool valid(const token& id) {
        if (active != this || !current || id.issued.lock() != current) return false;
        if (!matches(id.window)) current.reset();
        return current && id.issued.lock() == current;
    }

private:
    static inline thread_local discovery* active = nullptr;
    HANDLE app{}, ui{};
    DWORD pid{}, tid{};
    HWINEVENTHOOK hook{};
    std::shared_ptr<generation> current;

    static bool copy(HANDLE source, HANDLE& out) {
        HANDLE self = GetCurrentProcess();
        return source && DuplicateHandle(self, source, self, &out, 0, FALSE, DUPLICATE_SAME_ACCESS);
    }
    bool alive() const {
        return WaitForSingleObject(app, 0) == WAIT_TIMEOUT &&
               WaitForSingleObject(ui, 0) == WAIT_TIMEOUT;
    }
    bool matches(HWND h) const {
        DWORD owner = 0;
        return alive() && GetWindowThreadProcessId(h, &owner) == tid && owner == pid &&
               GetAncestor(h, GA_ROOT) == h && IsWindowVisible(h) &&
               GetWindowThreadProcessId(h, &owner) == tid && owner == pid && alive();
    }
    struct candidates {
        std::array<HWND, 512> items{};
        size_t count{};
    };
    static BOOL CALLBACK collect(HWND h, LPARAM param) noexcept {
        auto& list = *reinterpret_cast<candidates*>(param);
        if (IsWindowVisible(h)) {
            if (list.count == list.items.size()) return FALSE;
            list.items[list.count++] = h;
        }
        return TRUE;
    }
    static void CALLBACK changed(HWINEVENTHOOK source, DWORD, HWND, LONG object,
                                 LONG child, DWORD, DWORD) noexcept {
        if (active && active->hook == source && object == OBJID_WINDOW && child == 0)
            active->current.reset();
    }
};
} // namespace koku::windows
