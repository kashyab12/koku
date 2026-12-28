#pragma once
#include "client.hpp"
#include <cstring>
#include <memory>
#include <type_traits>
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

namespace native_cu {

// Borrow two dedicated local, overlapped byte pipe ends. One serialized caller.
// Only abort() may race with a transfer. Join callers before destruction.
class WindowsPipes {
    HANDLE responses, requests;
    struct Event {
        HANDLE value = CreateEventW(nullptr, TRUE, FALSE, nullptr);
        Event() { if (!value) throw std::runtime_error("Cannot create pipe event"); }
        Event(const Event&) = delete;
        ~Event() { CloseHandle(value); }
    } stop;

    // Windows can finish a cancelled operation after the caller has unwound.
    // Keep all kernel-visible storage independent of the caller and its spans.
    struct Operation {
        Event done;
        OVERLAPPED ov{};
        uint8_t bytes[65536];
        PTP_WAIT cleanup;

        static void CALLBACK finished(PTP_CALLBACK_INSTANCE, void* context, PTP_WAIT, TP_WAIT_RESULT) {
            delete static_cast<Operation*>(context);
        }
        Operation() : cleanup(CreateThreadpoolWait(finished, this, nullptr)) {
            if (!cleanup) throw std::runtime_error("Cannot reserve pipe cleanup");
        }
        ~Operation() { CloseThreadpoolWait(cleanup); }
    };
    std::unique_ptr<Operation> op = std::make_unique<Operation>();

    bool live(Clock::time_point end) const {
        return Clock::now() < end && WaitForSingleObject(stop.value, 0) == WAIT_TIMEOUT;
    }

    bool completed(Clock::time_point end) const {
        HANDLE events[]{stop.value, op->done.value};
        auto ms = std::chrono::ceil<std::chrono::milliseconds>(end - Clock::now()).count();
        return ms > 0 && WaitForMultipleObjects(2, events, FALSE,
            ms >= INFINITE ? INFINITE - 1 : DWORD(ms)) == WAIT_OBJECT_0 + 1;
    }

    template<class T>
    void transfer(HANDLE pipe, std::span<T> b, Clock::time_point end) {
        constexpr bool writing = std::is_const_v<T>;
        while (!b.empty()) {
            if (!op || !live(end) || !ResetEvent(op->done.value)) throw Unknown();
            auto& o = *op;
            o.ov = {};
            o.ov.hEvent = o.done.value;
            DWORD count = DWORD(b.size() < sizeof o.bytes ? b.size() : sizeof o.bytes);
            if constexpr (writing) std::memcpy(o.bytes, b.data(), count);
            if (!live(end)) throw Unknown();
            DWORD n = 0;
            BOOL ok;
            if constexpr (writing) ok = WriteFile(pipe, o.bytes, count, nullptr, &o.ov);
            else ok = ReadFile(pipe, o.bytes, count, nullptr, &o.ov);
            if (!ok) {
                if (GetLastError() != ERROR_IO_PENDING) throw Unknown();
                if (!completed(end)) {
                    CancelIoEx(pipe, &o.ov);
                    // Never wait for cancellation or race an already completed I/O.
                    auto* pending = op.release();
                    SetThreadpoolWait(pending->cleanup, pending->done.value, nullptr);
                    throw Unknown();
                }
            }
            if (!GetOverlappedResult(pipe, &o.ov, &n, FALSE) || !n || n > count || !live(end))
                throw Unknown();
            if constexpr (!writing) std::memcpy(b.data(), o.bytes, n);
            b = b.subspan(n);
        }
    }

public:
    WindowsPipes(HANDLE response_read, HANDLE request_write)
        : responses(response_read), requests(request_write) {
        if (responses == requests || GetFileType(responses) != FILE_TYPE_PIPE ||
            GetFileType(requests) != FILE_TYPE_PIPE)
            throw std::invalid_argument("Expected two private pipe ends");
    }
    WindowsPipes(const WindowsPipes&) = delete;
    WindowsPipes& operator=(const WindowsPipes&) = delete;
    void abort() noexcept { SetEvent(stop.value); }
    void read(std::span<uint8_t> b, Clock::time_point end) { transfer(responses, b, end); }
    void write(std::span<const uint8_t> b, Clock::time_point end) { transfer(requests, b, end); }
};
} // namespace native_cu
