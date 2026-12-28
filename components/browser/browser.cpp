#include "browser.hpp"

#include <set>
#include <stdexcept>
#include <utility>

namespace koku::browser {
namespace {
constexpr auto element = "element-6066-11e4-a52e-4f735466cecf";

// Resolve all selectors in one task. Passing the original elements back to
// WebDriver also makes detached references fail before script execution.
constexpr auto check = R"js(
const [url, fields, dialog, index, values, modal, witness, pins] = arguments;
if (window !== window.top || location.href !== url || !document.hasFocus() ||
    document.visibilityState !== 'visible' || document.readyState !== 'complete') return null;
function unique(selector) {
    const nodes = document.querySelectorAll(selector);
    return nodes.length === 1 ? nodes[0] : null;
}
const inputs = fields.map(unique), box = unique(dialog);
const refs = [document.documentElement, box, ...inputs];
if (!(box instanceof HTMLDialogElement) || box.open !== modal ||
    box.matches(':modal') !== modal || document.querySelectorAll(':modal').length !== Number(modal) ||
    (pins && !refs.every((node, i) => node === pins[i])) ||
    (witness && !unique(witness))) return null;
if (!inputs.every((node, i) => node instanceof HTMLInputElement &&
    node.value === values[i])) return null;
const target = inputs[index];
if (target !== document.activeElement || target.matches(':disabled') || target.readOnly ||
    target.type !== 'text' || !target.getClientRects().length ||
    box.contains(target) !== modal) return null;
return refs;
)js";

bool safe_id(const std::string& id) {
    return !id.empty() && id != "." && id != ".." &&
        id.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~")
            == std::string::npos;
}
} // namespace

Form::Form(Post post, std::string url, std::vector<std::string> inputs, std::string dialog)
    : post_(std::move(post)), url_(std::move(url)), inputs_(std::move(inputs)),
      dialog_(std::move(dialog)) {}

Form::Json Form::call(const std::string& path, const Json& body) {
    auto response = post_(path, body.dump());
    if (response.status != 200) throw std::runtime_error("WebDriver request failed");
    return Json::parse(response.body).at("value");
}

bool Form::valid(const State& state) const {
    return state.values.size() == inputs_.size() && state.focused < inputs_.size();
}

bool Form::matches(const State& state, bool binding) {
    auto args = Json::array({url_, inputs_, dialog_, state.focused, state.values,
                             state.modal, state.witness, pinned_});
    auto refs = call("/execute/sync", {{"script", check}, {"args", args}});
    if (!refs.is_array() || refs.size() != inputs_.size() + 2) return false;
    if (!binding) return refs == pinned_;
    std::set<std::string> ids;
    for (const auto& ref : refs) {
        auto id = ref.at(element).get<std::string>();
        if (ref.size() != 1 || !safe_id(id) || !ids.insert(id).second) return false;
    }
    pinned_ = std::move(refs);
    return true;
}

Result Form::bind(const State& state) {
    if (std::exchange(phase_, Phase::stopped) != Phase::fresh) return Result::refused;
    try {
        if (!valid(state) || !matches(state, true)) return Result::refused;
        current_ = state;
        phase_ = Phase::ready;
        return Result::verified;
    } catch (...) {
        return Result::refused;
    }
}

Result Form::key(const std::string& text, const State& after) {
    if (std::exchange(phase_, Phase::stopped) != Phase::ready) return Result::refused;
    bool attempted = false;
    try {
        if (!valid(after) || (after.values == current_.values &&
            after.focused == current_.focused && after.modal == current_.modal))
            return Result::refused;
        // A single printable ASCII key, End, Enter or Escape.
        if (!(text.size() == 1 && text[0] >= ' ' && text[0] <= '~') &&
            text != "\uE010" && text != "\uE007" && text != "\uE00C") return Result::refused;
        if (!matches(current_, false)) return Result::refused;
        const auto id = pinned_.at(current_.focused + 2).at(element).get<std::string>();
        attempted = true;
        if (!call("/element/" + id + "/value", {{"text", text}}).is_null() ||
            !matches(after, false)) return Result::unknown;
        current_ = after;
        phase_ = Phase::ready;
        return Result::verified;
    } catch (...) {
        return attempted ? Result::unknown : Result::refused;
    }
}
} // namespace koku::browser
