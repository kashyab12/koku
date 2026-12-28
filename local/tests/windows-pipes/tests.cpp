#include "windows_pipes.hpp"
#include "session_pool.hpp"
#include <algorithm>
#include <future>
#include <iostream>
#include <source_location>
#include <thread>

using namespace native_cu;
using namespace std::chrono_literals;
using Pool = SessionPool<WindowsPipes, 3>;
constexpr uint64_t G = (1ull << 53) + 1;
const Step press{G, MD_PRESS, {"label","op","0"}, {"label","op","1"}, {"button","Go"}};

void check(bool ok, std::source_location l = std::source_location::current()) {
    if (!ok) throw std::runtime_error("Check failed at line " + std::to_string(l.line()));
}
template<class E> void rejects(auto f, std::source_location l = std::source_location::current()) {
    try { f(); } catch (const E&) { return; }
    check(false, l);
}

struct Handle {
    HANDLE h{};
    Handle() = default;
    Handle(const Handle&) = delete;
    void reset() {
        if (h && h != INVALID_HANDLE_VALUE) CloseHandle(h);
        h = nullptr;
    }
    ~Handle() { reset(); }
};

struct Pipe {
    Handle host, child;
    explicit Pipe(bool input) {
        GUID id{};
        wchar_t suffix[40]{};
        check(CoCreateGuid(&id) == S_OK && StringFromGUID2(id, suffix, 40));
        auto name = std::wstring(L"\\\\.\\pipe\\koku-") + suffix;
        host.h = CreateNamedPipeW(name.c_str(), FILE_FLAG_OVERLAPPED |
            FILE_FLAG_FIRST_PIPE_INSTANCE | (input ? PIPE_ACCESS_OUTBOUND : PIPE_ACCESS_INBOUND),
            PIPE_TYPE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS, 1, 4096, 4096, 0, nullptr);
        check(host.h != INVALID_HANDLE_VALUE);
        SECURITY_ATTRIBUTES attrs{sizeof attrs, nullptr, TRUE};
        child.h = CreateFileW(name.c_str(), input ? GENERIC_READ : GENERIC_WRITE, 0,
                              &attrs, OPEN_EXISTING, SECURITY_SQOS_PRESENT | SECURITY_ANONYMOUS, nullptr);
        check(child.h != INVALID_HANDLE_VALUE);
        ULONG pid = 0;
        check(GetNamedPipeClientProcessId(host.h, &pid) && pid == GetCurrentProcessId());
    }
};

struct Pair {
    Pipe in{true}, out{false};
    auto io() { return std::make_unique<WindowsPipes>(out.host.h, in.host.h); }
};

struct Worker : Pair {
    Pipe err{false};
    Handle process;
    Worker() {
        STARTUPINFOEXW si{};
        si.StartupInfo.cb = sizeof si;
        si.StartupInfo.dwFlags = STARTF_USESTDHANDLES;
        si.StartupInfo.hStdInput = in.child.h;
        si.StartupInfo.hStdOutput = out.child.h;
        si.StartupInfo.hStdError = err.child.h;
        HANDLE ends[]{in.child.h, out.child.h, err.child.h};
        SIZE_T size = 0;
        InitializeProcThreadAttributeList(nullptr, 1, 0, &size);
        Bytes list(size);
        si.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(list.data());
        check(InitializeProcThreadAttributeList(si.lpAttributeList, 1, 0, &size));
        check(UpdateProcThreadAttribute(si.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
                                        ends, sizeof ends, nullptr, nullptr));
        PROCESS_INFORMATION pi{};
        BOOL ok = CreateProcessW(L".\\worker.exe", nullptr, nullptr, nullptr, TRUE,
            EXTENDED_STARTUPINFO_PRESENT | CREATE_NO_WINDOW, nullptr, nullptr, &si.StartupInfo, &pi);
        DeleteProcThreadAttributeList(si.lpAttributeList);
        check(ok != FALSE);
        process.h = pi.hProcess;
        CloseHandle(pi.hThread);
        in.child.reset();
        out.child.reset();
        err.child.reset();
    }
    void reap() {
        in.host.reset();
        check(WaitForSingleObject(process.h, 3000) == WAIT_OBJECT_0);
        DWORD code = 1;
        check(GetExitCodeProcess(process.h, &code) && code == 0);
        process.reset();
    }
    ~Worker() {
        if (process.h) {
            in.host.reset();
            if (WaitForSingleObject(process.h, 1000) != WAIT_OBJECT_0) {
                TerminateProcess(process.h, 1);
                WaitForSingleObject(process.h, 1000);
            }
        }
    }
};

void worker_test() {
    Worker w;
    auto io = w.io();
    Client c(*io);
    check(c.bind(42, "1080p").generation == G);
    auto data = c.frame(8294400).data;
    check(data.size() == 8294400 && std::all_of(data.begin(), data.end(), [](auto b){return b == 42;}));
    check(c.probe({"label","count",std::string(200000,'0')}).status == MD_UNMET);
    auto stale = press;
    --stale.generation;
    check(c.run({&stale,1}).status == MD_STALE);
    check(c.probe({"label","count","0"}).status == MD_OK);
    check(c.run({&press,1}).verified == 1);
    check(c.probe({"label","count","1"}).status == MD_OK);
    c.begin_wait(G+1, 5000);
    uint8_t marker[8];
    Pipe unused(true);
    WindowsPipes(w.err.host.h, unused.host.h).read(marker, Clock::now()+2s);
    check(!memcmp(marker, "waiting\n", 8) || !memcmp(marker,"waiting\r",8));
    auto start = Clock::now();
    c.cancel();
    check(c.receive().status == MD_CANCELLED && Clock::now()-start < 1s);
    io.reset();
    w.reap();
    std::cout << "v1 fake: frame=8294400 probe=200000 stale sends=0 verified sends=1 cancel+EOF passed\n";
}

Bytes take(HANDLE h, DWORD size) {
    Bytes bytes(size);
    DWORD n;
    for (DWORD pos = 0; pos < size; pos += n)
        check(ReadFile(h, bytes.data()+pos, size-pos, &n, nullptr) && n);
    return bytes;
}
void request(Pair& p, uint32_t cmd, uint32_t id) {
    auto h = take(p.in.child.h,8);
    check(wire::get(h.data()+4) == id);
    auto size = wire::get(h.data());
    check(size >= 12 && size <= 1048576);
    check(wire::get(take(p.in.child.h,size).data()) == cmd);
}
void reply(Pair& p, uint32_t id, uint64_t gen, uint8_t verified = 1, size_t length = 36) {
    Bytes b;
    wire::word(b,id);
    wire::word(b,MD_OK);
    b.resize(16); b[12] = verified;
    wire::wide(b,gen);
    b.resize(36);
    for (size_t i=0; i<length; ++i) {
        DWORD n;
        check(WriteFile(p.out.child.h,&b[i],1,&n,nullptr) && n == 1);
    }
}
void broken(int fault) {
    Pair p;
    auto io = p.io();
    Client c(*io);
    auto peer = std::async(std::launch::async,[&] {
        request(p,wire::Open,1);
        reply(p,1,G,0);
        request(p,wire::Run,2);
        if (fault == 0) reply(p,1,G);
        if (fault == 1) reply(p,2,G-1);
        if (fault == 2) reply(p,2,G,1,17);
        p.out.child.reset();
    });
    check(c.bind(42,"Fixture").generation == G);
    rejects<native_cu::Unknown>([&]{ c.run({&press,1}); });
    peer.get();
    check(c.stopped());
    rejects<std::logic_error>([&]{ c.run({&press,1}); });
    DWORD left = 1;
    check(PeekNamedPipe(p.in.child.h,nullptr,0,nullptr,&left,nullptr) && !left);
}

void lanes() {
    Pair stuck;
    Worker peer;
    Pool pool;
    auto io = stuck.io();
    auto* stop = io.get();
    auto a = pool.admit({1,1,1},std::move(io));
    auto b = pool.admit({2,2,2},peer.io());
    rejects<std::logic_error>([&]{ pool.bind(2,a,42,"Fixture"); });
    auto blocked = std::async(std::launch::async,[&] {
        rejects<native_cu::Unknown>([&]{ pool.bind(1,a,42,"Fixture"); });
    });
    request(stuck,wire::Open,1);
    check(pool.bind(2,b,42,"Fixture").generation == G);
    check(blocked.wait_for(0ms) == std::future_status::timeout);
    rejects<Pool::Busy>([&]{ pool.detach(a); });
    stop->abort();
    check(blocked.wait_for(1s) == std::future_status::ready);
    blocked.get();
    rejects<std::logic_error>([&]{pool.bind(1,a,42,"Fixture");});
    check(pool.detach(a).uncertain);
    stuck.in.child.reset();
    stuck.out.child.reset();
    pool.release_after_cleanup(a);
    rejects<std::logic_error>([&]{pool.bind(1,a,42,"Fixture");});
    check(pool.close(2,b).status == MD_OK);
    check(!pool.detach(b).uncertain);
    peer.reap();
    pool.release_after_cleanup(b);
    std::cout << "pool: foreign owner rejected, peer advanced, busy detach, abort, quarantine and release passed\n";
}
DWORD handles() {
    DWORD n;
    check(GetProcessHandleCount(GetCurrentProcess(),&n) != FALSE);
    return n;
}
void blocked(bool write) {
    Pair p;
    auto io = p.io();
    Bytes data(131072);
    auto start = Clock::now();
    auto end = start + 10ms;
    rejects<native_cu::Unknown>([&] {
        if (write) io->write(data,end);
        else io->read(data,end);
    });
    auto elapsed = Clock::now()-start;
    check(elapsed >= 9ms && elapsed < 500ms);
    io.reset();
}
int main() try {
    std::cout << std::unitbuf;
    worker_test();
    lanes();
    for (int i=0; i<4; ++i) broken(i);
    std::cout << "split reply, stale id, regressed generation, partial EOF, lost run, no replay passed\n";
    for (int i=0; i<8; ++i) blocked(i%2 != 0);
    DWORD before = handles();
    auto start = Clock::now();
    for (int i=0; i<100; ++i) blocked(i%2 != 0);
    auto end = Clock::now()+1s;
    while (handles() > before && Clock::now()<end) SwitchToThread();
    DWORD after = handles();
    std::cout << "50 blocked reads + 50 blocked writes, total ms="
              << std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-start).count()
              << " handles=" << before << " -> " << after << "\n";
    check(after <= before);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
