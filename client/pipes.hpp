#pragma once
#include "client.hpp"
#include <cerrno>
#include <climits>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <type_traits>
#include <unistd.h>

namespace native_cu {

// Borrow both ends exclusively. Their owner closes them after the last exchange.
class Pipes {
    int responses, requests;

    static void nonblocking(int fd) {
        int flags = fcntl(fd, F_GETFL);
        if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0)
            throw std::runtime_error("Cannot configure private pipe");
    }

    static ssize_t send(int fd, const void* data, size_t size) {
#ifdef F_SETNOSIGPIPE
        return ::write(fd, data, size);
#else
        // Contain EPIPE on this thread without changing the host's disposition
        // or consuming a signal that was already pending.
        sigset_t pipe, old, pending;
        sigemptyset(&pipe);
        sigaddset(&pipe, SIGPIPE);
        if (pthread_sigmask(SIG_BLOCK, &pipe, &old)) throw Unknown();
        if (sigpending(&pending)) {
            pthread_sigmask(SIG_SETMASK, &old, nullptr);
            throw Unknown();
        }
        auto n = ::write(fd, data, size);
        int error = errno;
        if (n < 0 && error == EPIPE && !sigismember(&pending, SIGPIPE)) {
            timespec zero{};
            while (sigtimedwait(&pipe, nullptr, &zero) < 0 && errno == EINTR) {}
        }
        if (pthread_sigmask(SIG_SETMASK, &old, nullptr)) throw Unknown();
        errno = error;
        return n;
#endif
    }

    template<class T>
    static void transfer(int fd, std::span<T> b, Clock::time_point end) {
        constexpr bool writing = std::is_const_v<T>;
        while (!b.empty()) {
            auto ms = std::chrono::ceil<std::chrono::milliseconds>(end - Clock::now()).count();
            if (ms <= 0) throw Unknown();
            pollfd p{fd, writing ? POLLOUT : POLLIN, 0};
            int ready = ::poll(&p, 1, ms > INT_MAX ? INT_MAX : int(ms));
            if (ready < 0 && errno == EINTR) continue;
            if (ready <= 0 || Clock::now() >= end) throw Unknown();
            // A hung-up writer can still have a complete reply buffered.
            ssize_t n;
            if constexpr (writing) n = send(fd, b.data(), b.size());
            else n = ::read(fd, b.data(), b.size());
            if (n < 0 && (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK)) continue;
            if (n <= 0) throw Unknown();
            b = b.subspan(size_t(n));
        }
    }

public:
    Pipes(int response_read, int request_write)
        : responses(response_read), requests(request_write) {
        nonblocking(responses);
        nonblocking(requests);
#ifdef F_SETNOSIGPIPE
        if (fcntl(requests, F_SETNOSIGPIPE, 1) < 0)
            throw std::runtime_error("Cannot suppress SIGPIPE");
#endif
    }
    Pipes(const Pipes&) = delete;
    Pipes& operator=(const Pipes&) = delete;
    void read(std::span<uint8_t> b, Clock::time_point end) { transfer(responses, b, end); }
    void write(std::span<const uint8_t> b, Clock::time_point end) { transfer(requests, b, end); }
};
} // namespace native_cu
