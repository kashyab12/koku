# Windows byte pipes

Include `windows_pipes.hpp` on Windows with C++20. The existing
`Koku::client` interface supplies the include paths. The transport uses
Kernel32 and the Windows thread pool. It keeps the existing v1 framing
and does no process launch, target selection or desktop work.

```cpp
#include "windows_pipes.hpp"
#include "session_pool.hpp"

using Pool = native_cu::SessionPool<native_cu::WindowsPipes, 8>;
Pool pool;
auto stream = std::make_unique<native_cu::WindowsPipes>(responseRead, requestWrite);
auto lane = pool.admit({agentId, desktopId, streamId}, std::move(stream));
```

For direct use, construct `native_cu::Client client(transport);` with a
live WindowsPipes lvalue. Serialize all calls. Use a fresh stream for each
worker and owner. Keep the pool and its handles inside the trusted host.

## Host contract

* Borrow two distinct, exclusively owned local named pipe handles. Create
  the host ends with FILE_FLAG_OVERLAPPED, byte mode and PIPE_WAIT.
  Anonymous CreatePipe ends and synchronous handles can block past the
  deadline. GetFileType alone cannot establish these preconditions.
  Do not associate the handles with a completion port or change completion
  notification modes.
* Generate a private name per direction. Use first-instance creation,
  local-only clients, a single instance, appropriate access controls and
  verified peer identity. Pass only the synchronous worker ends and a
  separate stderr via an explicit inheritance list. Close the parent's
  copies of those worker ends immediately. See the local fixture.
* The Client supplies one absolute steady-clock deadline for the request,
  cancellation and response including payload. Each direction advances
  by completed bytes. No flush, reconnect or resubmission on error.
  Client.cancel() sends the v1 cancel record before receive. Drain the
  reply. A cancellation request does not prove that dispatch stopped.
* For forced retirement, revoke admission and call transport.abort() to
  wake a blocked transfer. This sticky signal is the only concurrent
  operation. Keep its trusted reference pinned until the caller exits.
  It cannot undo a send or interrupt the worker's own code. Treat a race
  with completion as potentially dispatched. Pool revoke alone does not
  signal the transport.
* On timeout or abort the transport requests targeted cancellation. The
  outstanding operation retains its own event, OVERLAPPED and 64 KiB
  buffer until Windows signals completion. No caller memory is borrowed
  during deferred cleanup. Keep the module loaded through cleanup. This
  bounds the caller's wait on local pipes, without a hard real-time
  guarantee or a bound on kernel completion.
* On Unknown or MD_UNKNOWN retire permanently. Never retry an uncertain
  request. Join callers, detach, destroy the transport, close the host
  ends and reap the worker under a host deadline. Contain a stuck worker
  separately. Reconcile uncertain effects before release_after_cleanup.
  Use the same teardown order after a clean close.

## Packaging and test

The SDK export includes this header and guide. The fake worker fixture
runs separately from the source checkout.

From the driver root in an x64 Visual Studio 2022 Developer Command Prompt
with LLVM clang-cl under Program Files, run the following with a fresh
output directory. The script uses clang-cl for the worker and fake DLL,
and MSVC with /W4 /WX for the consumer. Delete the output after testing.

```bat
local\tests\windows-pipes\check.cmd "%TEMP%\koku-test-%RANDOM%-%RANDOM%"
```
