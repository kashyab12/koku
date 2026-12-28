// One read per process. No stage, expected address or expected cell values.
#include <atspi/atspi.h>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include "calc.hpp"

namespace mako::calc {
namespace {
using std::string;
using Node = std::shared_ptr<AtspiAccessible>;

void require(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}

template<class F, class... Args>
auto call(F fn, Args... args) {
    GError* error = nullptr;
    auto result = fn(args..., &error);
    if (error) {
        string message = error->message;
        g_error_free(error);
        throw std::runtime_error(message);
    }
    return result;
}

template<class T>
auto own(T* p) {
    require(p, "missing object");
    return std::shared_ptr<T>(p, g_object_unref);
}

string take(char* p) {
    require(p, "missing string");
    std::unique_ptr<char, decltype(&g_free)> value(p, g_free);
    return value.get();
}

string name(const Node& n) { return take(call(atspi_accessible_get_name, n.get())); }
int count(const Node& n) {
    int size = call(atspi_accessible_get_child_count, n.get());
    require(size >= 0, "child count");
    return size;
}

Node child(Node n, std::initializer_list<int> path) {
    for (int i : path) {
        atspi_accessible_clear_cache(n.get());
        n = own(call(atspi_accessible_get_child_at_index, n.get(), i));
    }
    return n;
}

auto snapshot(const Node& n) {
    atspi_accessible_clear_cache(n.get());
    auto states = own(atspi_accessible_get_state_set(n.get()));
    require(!atspi_state_set_contains(states.get(), ATSPI_STATE_DEFUNCT), "defunct");
    return states;
}

bool state(const Node& n, AtspiStateType flag) {
    return atspi_state_set_contains(snapshot(n).get(), flag);
}

string text(const Node& n) {
    auto t = own(atspi_accessible_get_text_iface(n.get()));
    return take(call(atspi_text_get_text, t.get(), 0, -1));
}

string path(const Node& n) {
    auto p = ATSPI_OBJECT(n.get())->path;
    require(p, "path");
    return p;
}

Node window(const string& title, const string& pid, const string& expectedPath) {
    auto desktop = own(atspi_get_desktop(0));
    Node match;
    for (int i=0, apps=count(desktop); i<apps; ++i) {
        auto app = child(desktop, {i});
        for (int j=0, windows=count(app); j<windows; ++j) {
            auto w = child(app, {j});
            if (name(w) != title) continue;
            require(!match, "duplicate window");
            match = w;
        }
    }
    require(match && path(match)==expectedPath &&
            std::to_string(call(atspi_accessible_get_process_id, match.get()))==pid &&
            state(match, ATSPI_STATE_ACTIVE), "window");
    return match;
}

string display(const Node& cell) {
    auto value = text(cell);
    require(value.find('=') == string::npos, "ambiguous display");
    auto attrs = call(atspi_accessible_get_attributes, cell.get());
    require(attrs, "attributes");
    std::unique_ptr<GHashTable, decltype(&g_hash_table_unref)> hold(attrs, g_hash_table_unref);
    auto formula = static_cast<const char*>(g_hash_table_lookup(attrs, "Formula"));
    require(formula, "formula attribute");
    return *formula ? value+"="+formula : value;
}

Editor readView(const Node& win, const Book& book) {
    const auto& uri = book.identity.url;
    const auto& sheet = book.sheets.at(book.active);
    auto panel = child(win, {0,1,0,1});
    auto doc = child(panel, {0,4});
    auto bar = child(panel, {2});
    auto grid = child(doc, {0});
    require(name(doc)==uri+" - LibreOffice Spreadsheets", "uri");
    int children = count(doc);
    require((children==1 || children==2) && state(grid, ATSPI_STATE_FOCUSED), "grid");
    bool editing = children==2;
    int index = 4;
    for (string label : {"Formula","Cancel","Accept"}) {
        auto button = child(bar, {index++});
        require(name(button)==label, "toolbar label");
        auto flags = snapshot(button);
        for (auto flag : {ATSPI_STATE_SHOWING, ATSPI_STATE_VISIBLE,
                          ATSPI_STATE_SENSITIVE, ATSPI_STATE_ENABLED})
            require(bool(atspi_state_set_contains(flags.get(),flag))==(label=="Formula" ? !editing : editing), "toolbar");
    }
    auto box = text(child(bar, {0,0,0,0,0,0,0,0}));
    std::optional<string> buffer;
    if (editing) {
        auto editor = child(doc, {1});
        require(name(editor)=="Cell "+box && count(editor)==1, "editor");
        auto p = child(editor, {0});
        auto flags = snapshot(p);
        require(take(call(atspi_accessible_get_role_name,p.get()))=="paragraph" &&
                atspi_state_set_contains(flags.get(), ATSPI_STATE_ACTIVE) && atspi_state_set_contains(flags.get(), ATSPI_STATE_FOCUSED) &&
                atspi_state_set_contains(flags.get(), ATSPI_STATE_EDITABLE), "focus");
        buffer = text(p);
        require(!buffer->empty() && buffer->size()<=128 && buffer->find_first_not_of("0123456789")==string::npos, "buffer");
    }
    auto table = own(atspi_accessible_get_table_iface(grid.get()));
    auto selection = own(atspi_accessible_get_selection_iface(grid.get()));
    string hits;
    require(name(grid)=="Sheet "+sheet.name && box==book.selection, "selection");
    require(book.region.rows>0 && book.region.columns>0 && book.region.columns<=26 &&
            book.region.rows<=256 && sheet.cells.size()==size_t(book.region.rows*book.region.columns), "region");
    for (int row=0; row<book.region.rows; ++row) for (int col=0; col<book.region.columns; ++col) {
        auto cell = own(call(atspi_table_get_accessible_at,table.get(),row,col));
        string address = string(1,"ABCDEFGHIJKLMNOPQRSTUVWXYZ"[col])+std::to_string(row+1);
        require(name(cell)==address, "cell");
        require(!state(cell,ATSPI_STATE_SELECTED) &&
                    !call(atspi_table_is_selected,table.get(),row,col), "selection");
        if (state(cell,ATSPI_STATE_FOCUSED)) hits += (hits.empty()?"":",")+address;
        const auto& expected = sheet.cells.at(row*book.region.columns+col);
        require(display(cell)==expected.display+expected.formula, "model/view");
    }
    int selected = call(atspi_selection_get_n_selected_children,selection.get());
    require(selected==0 && hits==box, "focus");
    return {path(doc),path(grid),buffer};
}
}

Editor gtkEditor(const Book& book, int pid, const string& windowPath) {
    return readView(window(book.identity.title,std::to_string(pid),windowPath), book);
}
}
