#pragma once
#include "client.hpp"
#include <cerrno>
#include <csignal>
#include <fcntl.h>
#include <poll.h>
#include <spawn.h>
#include <string_view>
#include <type_traits>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

namespace native_cu {
struct Channel {
    int fd[2]{-1, -1};
    Channel() {
        if (socketpair(AF_UNIX, SOCK_STREAM, 0, fd)) throw std::runtime_error("socketpair");
    }
    Channel(const Channel&) = delete;
    Channel& operator=(const Channel&) = delete;
    ~Channel() {
        for (int s : fd) if (s >= 0) ::close(s);
    }
    void parent() {
        ::close(fd[1]);
        fd[1] = -1;
        if (fcntl(fd[0], F_SETFL, O_NONBLOCK)) throw std::runtime_error("fcntl");
#ifdef __APPLE__
        int yes = 1;
        if (setsockopt(fd[0], SOL_SOCKET, SO_NOSIGPIPE, &yes, sizeof yes))
            throw std::runtime_error("SO_NOSIGPIPE");
#endif
    }
    template<class Buffer>
    void transfer(Buffer bytes, Clock::time_point end) {
        while (!bytes.empty()) {
            auto ms = std::chrono::ceil<std::chrono::milliseconds>(end - Clock::now()).count();
            if (ms <= 0) throw Unknown();
            constexpr bool reading = !std::is_const_v<typename Buffer::element_type>;
            pollfd p{fd[0], reading ? POLLIN : POLLOUT, 0};
            int ready = poll(&p, 1, int(ms));
            if (ready < 0 && errno == EINTR) continue;
            if (ready <= 0) throw Unknown();
            ssize_t n;
            if constexpr (reading) n = recv(p.fd, bytes.data(), bytes.size(), 0);
            else {
#ifdef __APPLE__
                n = send(p.fd, bytes.data(), bytes.size(), 0);
#else
                n = send(p.fd, bytes.data(), bytes.size(), MSG_NOSIGNAL);
#endif
            }
            if (n < 0 && (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK)) continue;
            if (n <= 0) throw Unknown();
            bytes = bytes.subspan(size_t(n));
        }
    }
};

struct Actions {
    posix_spawn_file_actions_t a;
    Actions() {
        if (posix_spawn_file_actions_init(&a)) throw std::runtime_error("spawn init");
    }
    Actions(const Actions&) = delete;
    Actions& operator=(const Actions&) = delete;
    ~Actions() { posix_spawn_file_actions_destroy(&a); }
    void connect(Channel& pair, int to, int second = -1) {
        if (pair.fd[0] <= 2 || pair.fd[1] <= 2 ||
            posix_spawn_file_actions_addclose(&a, pair.fd[0]) ||
            posix_spawn_file_actions_adddup2(&a, pair.fd[1], to) ||
            (second >= 0 && posix_spawn_file_actions_adddup2(&a, pair.fd[1], second)) ||
            posix_spawn_file_actions_addclose(&a, pair.fd[1]))
            throw std::runtime_error("spawn descriptors");
    }
};

// Private build directory containing only the trusted worker and v1 fake.
class Fixture {
    Channel stream;
    std::optional<Channel> errors;
    pid_t child = -1;
public:
    explicit Fixture(const std::string& dir, bool capture = false) {
        wire::require(dir.starts_with('/'));
        Actions actions;
        actions.connect(stream, 0, 1);
        if (capture) actions.connect(errors.emplace(), 2);
        std::string exe = dir + "/worker";
        std::string adapter = "MD_ADAPTER=" + dir + "/md_fake.so";
        char* argv[]{exe.data(), nullptr};
        char* env[]{adapter.data(), nullptr};
        if (posix_spawn(&child, argv[0], &actions.a, nullptr, argv, env))
            throw std::runtime_error("worker spawn");
        try {
            stream.parent();
            if (errors) errors->parent();
        } catch (...) { stop(); throw; }
    }
    ~Fixture() { stop(); }
    void stop() noexcept {
        if (child <= 0) return;
        // Never infer delivery from exit. Reap only our disposable child.
        kill(child, SIGKILL);
        while (waitpid(child, nullptr, 0) < 0 && errno == EINTR) {}
        child = -1;
    }
    void write(std::span<const uint8_t> b, Clock::time_point end) { stream.transfer(b, end); }
    void read(std::span<uint8_t> b, Clock::time_point end) { stream.transfer(b, end); }
    void waiting() {
        uint8_t buf[8];
        errors.value().transfer(std::span<uint8_t>(buf), Clock::now() + std::chrono::seconds(2));
        if (std::string_view(reinterpret_cast<char*>(buf), 8) != "waiting\n") throw Unknown();
    }
};
} // namespace native_cu
