# Cooperative browser forms

Use this optional C++20 component with a fresh, private Chromium or Firefox
WebDriver session and a generated page you control. The caller creates the
session, navigates to that page and destroys the browser and profile even on
failure. No stock desktop adapter, protocol or command changes are involved.

Install CMake 3.21+ and nlohmann_json 3.10+ with its CMake package.
Configure with `-DKOKU_BROWSER=ON` and link `Koku::browser`.
For standalone checks run these from the repository root with `out` set to a private build directory.

    cmake -S local/tests/browser -B "$out"
    cmake --build "$out"
    ctest --test-dir "$out" --output-on-failure

Supply a synchronous callback that POSTs the JSON body once relative to
`/session/<id>` on the private driver and returns the raw HTTP status and
body. Set bounded transport deadlines. Disable redirects, automatic retries
and request logging. Throw on transport failure. Use one owner on one
thread with no concurrent input, navigation or callback reentry.

```cpp
#include "browser.hpp"
using namespace koku::browser;

Result open_review(Post post, std::string url) {
    Form form(post, url, {"#order", "#guard", "#note"}, "dialog");
    auto result = form.bind({0, {"A", "B", "memo"}, false, ""});
    if (result != Result::verified) return result;
    return form.key("\uE007", {2, {"A", "B", "memo"}, true, ""});
}
```

Supply unique CSS selectors in field order. Include the decoy and the
dialog input even while hidden. State gives the focused field index, all
values, whether the native dialog is modal, and an optional unique CSS
witness such as a specific list row. Bind only once the generated form
has focus and is fully loaded. Binding pins the root, dialog and every
input. Each key checks that state again, sends one Element Send Keys to
the pinned input, then checks the next state including focus. The script
only observes. It never edits, focuses or dispatches events.

Use printable ASCII, End (U+E010), Enter (U+E007) or Escape (U+E00C).
Require an actual change to values, focus or modal state at each step.
A refusal means this call sent no key. An unknown result means the key
may have taken effect. Both retire the form. Stop the workflow and keep
independent evidence. Never replay the key on another session.

The checks cover a single top-level document, ordinary text inputs and
one native dialog present throughout. There is a gap between the check
and the W3C action. The browser may refocus the target. A page changing
during that gap or reacting asynchronously can yield an unknown result.
A verified state does not prove attribution, caret position, persistence
or effects outside the observed form. Use an independent application
witness for those claims.
