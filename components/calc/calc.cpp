#include "uno.hpp"

namespace mako::calc {
using namespace detail;
namespace {
Cell readCell(const Reference<table::XCell>& cell) {
    check(!cell->getError(),"cell error");
    auto text=query<text::XTextRange>(cell)->getString();
    auto display=text.isEmpty()?string{}:field(text);
    auto input=cell->getFormula();
    switch(cell->getType()) {
    case table::CellContentType_EMPTY:
        check(display.empty() && input.isEmpty(),"empty");
        return {Kind::empty,{},{},{}};
    case table::CellContentType_TEXT:
        check(field(input)==display,"text");
        return {Kind::text,display,{},{}};
    case table::CellContentType_VALUE:
        return {Kind::number,display,{},cell->getValue()};
    case table::CellContentType_FORMULA: {
        auto expr=field(input);
        sal_Int32 result{};
        check(expr.starts_with('=') && (query<beans::XPropertySet>(cell)->getPropertyValue(
            OUString::createFromAscii("FormulaResultType2"))>>=result)
            && result==sheet::FormulaResult::VALUE,"numeric formula");
        return {Kind::formula,display,expr,cell->getValue()};
    }
    default: throw std::runtime_error("type");
    }
}
Book readBook(const Handles& id, Region region) {
    auto sheets=query<sheet::XSpreadsheetDocument>(id.model)->getSheets();
    auto names=sheets->getElementNames();
    check(names.getLength()<=32,"sheet limit");
    auto active=query<sheet::XSpreadsheetView>(id.controller)->getActiveSheet();
    auto sel=query<view::XSelectionSupplier>(id.controller)->getSelection();
    auto a=query<sheet::XCellAddressable>(sel)->getCellAddress();
    auto range=query<sheet::XCellRangeAddressable>(sel)->getRangeAddress();
    check(query<lang::XServiceInfo>(sel)->supportsService(
        OUString::createFromAscii("com.sun.star.sheet.SheetCell")) &&
        range.Sheet==a.Sheet && range.StartColumn==a.Column && range.EndColumn==a.Column &&
        range.StartRow==a.Row && range.EndRow==a.Row &&
        a.Sheet>=0 && a.Sheet<names.getLength() &&
        query<container::XNamed>(active)->getName()==names[a.Sheet] &&
        a.Column>=0 && a.Column<region.columns && a.Row>=0 && a.Row<region.rows,"selection");
    Book book{id.identity,region,{},a.Sheet,string(1,char('A'+a.Column))+std::to_string(a.Row+1),
              bool(query<util::XModifiable>(id.model)->isModified())};
    for(const auto& name:names) {
        auto tab=query<sheet::XSpreadsheet>(sheets->getByName(name));
        Sheet sheet{field(name),{}};
        for(int row=0;row<region.rows;++row) for(int col=0;col<region.columns;++col)
            sheet.cells.push_back(readCell(tab->getCellByPosition(col,row)));
        book.sheets.push_back(std::move(sheet));
    }
    return book;
}
}
struct Session::Impl {
    Region region;
    Window window;
    Reference<frame::XDesktop> desk;
    Handles pinned;
    detail::Once once;
    std::shared_ptr<const int> origin=std::make_shared<const int>(0);
    Impl(const string& pipe, Region r, Window w):region(r),window(std::move(w)),desk(connect(pipe)),pinned(identify(desk)) {
        check(r.columns>0 && r.columns<=26 && r.rows>0 && r.rows<=256,"region");
    }
};
Session::Session(const string& pipe, Region region, Window w):impl(std::make_unique<Impl>(pipe,region,std::move(w))) {}
Session::~Session() = default;
Identity Session::identity() const {
    check(identify(impl->desk)==impl->pinned,"identity");
    return impl->pinned.identity;
}
Book Session::read() const {
    identity();
    auto book=readBook(impl->pinned,impl->region);
    identity();
    return book;
}
Observation Session::observe() const {
    auto book=read();
    auto editor=gtkEditor(book,impl->window.pid,impl->window.path);
    check(!editor.documentPath.empty() && !editor.gridPath.empty() && read()==book,"unstable");
    Observation obs;
    obs.committed=std::move(book);
    obs.editor=std::move(editor);
    obs.origin=impl->origin;
    return obs;
}
Receipt Session::storeOnce(const Observation& approved, const Guard& guard) noexcept {
    Reference<frame::XStorable> file;
    return impl->once.run([&] {
        const auto& book=approved.committed;
        if (approved.origin!=impl->origin || !book.dirty || approved.editor.pending || !book.identity.url.starts_with("file:///") ||
            !guard(identity()) || observe()!=approved || observe()!=approved) return false;
        file=query<frame::XStorable>(impl->pinned.model);
        return file->hasLocation() && !file->isReadonly() && field(file->getLocation())==book.identity.url &&
               guard(book.identity) && identity()==book.identity;
    }, [&] { file->store(); }, [&] {
        auto clean=approved;
        clean.committed.dirty=false;
        return observe()==clean && observe()==clean;
    });
}
}
