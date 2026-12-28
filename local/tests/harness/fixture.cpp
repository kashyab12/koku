// Single-threaded launcher. The owner supplies only standard descriptors.
#include "pipes.hpp"
#include <iostream>
#include <string_view>
#include <sys/wait.h>
#include "stdio.hpp"

namespace {
static_assert(KOKU_WORKER[0] == '/' && KOKU_FIXTURE[0] == '/');

struct Pipe {
    int fd[2];
    Pipe() {
        if (pipe(fd)) throw std::runtime_error("pipe");
    }
    Pipe(const Pipe&) = delete;
    void drop(int i) {
        if (fd[i] >= 0) close(fd[i]);
        fd[i] = -1;
    }
    ~Pipe() { drop(0); drop(1); }
};

struct Worker {
    Pipe request, response;
    pid_t pid;
    Worker() : pid(fork()) {
        if (pid < 0) throw std::runtime_error("fork");
        if (!pid) {
            if (dup2(request.fd[0], 0) < 0 || dup2(response.fd[1], 1) < 0) _exit(126);
            for (auto p : {&request, &response}) { p->drop(0); p->drop(1); }
            char adapter[] = "MD_ADAPTER=" KOKU_FIXTURE;
            char* env[] = {adapter, nullptr};
            execle(KOKU_WORKER, "worker", static_cast<char*>(nullptr), env);
            _exit(127);
        }
        request.drop(0);
        response.drop(1);
    }
    ~Worker() {
        request.drop(1);
        response.drop(0);
        if (!closed) kill(pid, SIGKILL);
        int status;
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
    }
    bool closed = false;
};

void check(const native_cu::Reply& reply) {
    if (reply.status != MD_OK) throw std::runtime_error("observation failed");
}

struct Fixture {
    Worker worker;
    native_cu::Pipes pipes{worker.response.fd[0], worker.request.fd[1]};
    native_cu::Client<native_cu::Pipes> client{pipes};
    Fixture() { check(client.bind(42, "Fixture")); }
    std::string read(std::size_t cap) {
        auto tree = client.tree(cap);
        check(tree);
        return {tree.data.begin(), tree.data.end()};
    }
    void finish() {
        check(client.close());
        worker.closed = true;
    }
};
}

int main(int argc, char** argv) try {
    for (int i = 0; i < 3; ++i) if (fcntl(i, F_GETFD) < 0) return 2;
    if (signal(SIGCHLD, SIG_DFL) == SIG_ERR || signal(SIGPIPE, SIG_IGN) == SIG_ERR) return 1;
    std::optional<Fixture> fixture;
    koku::harness::Observer observer([&](std::size_t cap) {
        if (!fixture) fixture.emplace();
        return fixture->read(cap);
    });
    int status = koku::harness::run(observer, argc, argv, std::cin, std::cout);
    if (!status && fixture) fixture->finish();
    return status;
} catch (...) {
    std::cerr << "Koku session ended. Discard this stream.\n";
    return 1;
}
