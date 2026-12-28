#include "background.hpp"
#include "listener.hpp"
#include "../uno.hpp"
#include <com/sun/star/frame/XComponentLoader.hpp>
#include <com/sun/star/document/MacroExecMode.hpp>
#include <com/sun/star/document/UpdateDocMode.hpp>
#include <com/sun/star/sheet/XCalculatable.hpp>
#include <fstream>
#include <filesystem>
#include <sys/stat.h>
#include <unistd.h>

namespace mako::calc::background {
using namespace detail;
namespace {
bool bounded(int n) { return n>=-999999 && n<=999999; }
size_t index(const Plan& p) {
    return p.edit.row*p.region.columns+p.edit.column;
}
Plan validated(const Plan& p) {
    const auto& e=p.edit;
    auto [cols,rows]=p.region;
    check(!p.original.empty() && p.original.size()<=1048576 &&
          cols>=1 && cols<=16 && rows>=1 && rows<=16 && p.cells.size()==size_t(cols*rows) &&
          e.column>=0 && e.column<cols && e.row>=0 && e.row<rows &&
          !e.sheet.empty() && e.sheet.size()<=31 &&
          e.sheet.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")==string::npos,
          "grid");
    for(size_t j=0;j<p.cells.size();++j) {
        const auto& c=p.cells[j];
        check(bounded(c.before) && bounded(c.after),"integer range");
        if(j==index(p)) {
            check(c.formula.empty() && c.before==e.before && c.after==e.after &&
                  e.before!=e.after,"target");
        } else if(c.formula.empty()) {
            check(c.before==c.after,"unrelated edit");
        } else {
            check(c.formula.size()<=128 && c.formula.starts_with('=') &&
                  c.formula.find_first_not_of("=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-*/()") == string::npos,
                  "formula expectation");
        }
    }
    return p;
}
OUString str(const char* s) { return OUString::createFromAscii(s); }
string bytes(const string& path) {
    struct stat st{}, dir{};
    auto parent=std::filesystem::path(path).parent_path();
    check(path.starts_with('/') && path.ends_with(".fods") &&
          path.find_first_not_of("/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")==string::npos &&
          std::filesystem::canonical(path)==path && stat(parent.c_str(),&dir)==0 &&
          dir.st_uid==geteuid() && !(dir.st_mode&0077) && lstat(path.c_str(),&st)==0 &&
          S_ISREG(st.st_mode) && st.st_uid==geteuid() && st.st_nlink==1 &&
          st.st_size>0 && st.st_size<=1048576,"private file");
    string data(st.st_size,'\0');
    std::ifstream f(path,std::ios::binary);
    check(f.read(data.data(),st.st_size) && f.peek()==EOF,"file read");
    return data;
}
struct Document {
    Instance instance;
    Guard guard;
    string expectedBytes;
    string inode;
    Reference<frame::XDesktop> desk;
    Reference<frame::XModel2> model;
    Reference<frame::XStorable> file;
    const Plan& plan;

    bool owns(Stage stage) const {
        if(!guard(instance,stage)) return false;
        auto path=std::filesystem::path(instance.path);
        auto lock=path.parent_path()/(".~lock."+path.filename().string()+"#");
        auto status=std::filesystem::symlink_status(lock);
        if(stage==Stage::emptyDesktop ? std::filesystem::exists(status)
                                      : !std::filesystem::is_regular_file(status)) return false;
        return detail_linux::listener(instance)==inode;
    }
    bool unchanged(Stage stage) const {
        return owns(stage) && bytes(instance.path)==expectedBytes;
    }
    Document(const Instance& i, Guard g, const Plan& p, const string& expected)
        :instance(i),guard(std::move(g)),expectedBytes(expected),plan(p) {
        check(i.ownership==Ownership::exclusiveGenerated && i.pid>1 && guard,"private instance required");
        check(guard(instance,Stage::emptyDesktop),"host ownership");
        inode=detail_linux::listener(i);
        check(!inode.empty() && unchanged(Stage::emptyDesktop),"headless listener or file");
        desk=connect(i.pipe);
        check(unchanged(Stage::emptyDesktop) && !desk->getComponents()->createEnumeration()->hasMoreElements() &&
              !desk->getCurrentComponent().is() &&
              query<frame::XFramesSupplier>(desk)->getFrames()->getCount()==0 &&
              unchanged(Stage::emptyDesktop),"occupied desktop");
        uno::Sequence<beans::PropertyValue> args(4);
        args[0].Name=str("Hidden");
        args[0].Value<<=true;
        args[1].Name=str("MacroExecutionMode");
        args[1].Value<<=document::MacroExecMode::NEVER_EXECUTE;
        args[2].Name=str("UpdateDocMode");
        args[2].Value<<=document::UpdateDocMode::NO_UPDATE;
        args[3].Name=str("FilterName");
        args[3].Value<<=str("OpenDocument Spreadsheet Flat XML");
        auto url=str(("file://"+i.path).c_str());
        model=query<frame::XModel2>(query<frame::XComponentLoader>(desk)->loadComponentFromURL(
            url,str("_blank"),0,args));
        check(unchanged(Stage::loaded),"loaded guard");
        file=query<frame::XStorable>(model);
    }
    Reference<sheet::XSpreadsheet> grid() const {
        auto url=str(("file://"+instance.path).c_str());
        check(query<frame::XModel2>(single(desk->getComponents()->createEnumeration()))==model &&
              model->getURL()==url && file->hasLocation() && file->getLocation()==url &&
              !file->isReadonly(),"identity");
        auto sheets=query<sheet::XSpreadsheetDocument>(model)->getSheets();
        auto names=sheets->getElementNames();
        check(names.getLength()==1 && names[0]==str(plan.edit.sheet.c_str()),"sheet");
        return query<sheet::XSpreadsheet>(sheets->getByName(names[0]));
    }
    Values read(Stage stage, Reference<table::XCell>* target=nullptr) const {
        check(unchanged(stage),"read authorization");
        auto sheet=grid();
        const bool dirty=stage==Stage::beforeStore;
        const bool changed=dirty || expectedBytes!=plan.original;
        Values result{{},dirty};
        const int cols=plan.region.columns;
        for(size_t j=0;j<plan.cells.size();++j) {
            auto cell=query<table::XCell>(sheet->getCellByPosition(j%cols,j/cols));
            const auto& c=plan.cells[j];
            int expected=changed?c.after:c.before;
            if(c.formula.empty()) {
                check(cell->getType()==table::CellContentType_VALUE,"literal");
            } else {
                sal_Int32 type{};
                check(cell->getType()==table::CellContentType_FORMULA &&
                      cell->getFormula()==str(c.formula.c_str()) &&
                      (query<beans::XPropertySet>(cell)->getPropertyValue(str("FormulaResultType2"))>>=type) &&
                      type==sheet::FormulaResult::VALUE,"formula");
            }
            check(!cell->getError() && cell->getValue()==expected,"value");
            result.numbers.push_back(expected);
            if(target && j==index(plan)) *target=cell;
        }
        check(query<util::XModifiable>(model)->isModified()==dirty && unchanged(stage),"snapshot");
        return result;
    }
};
}
struct Job::Impl {
    Plan plan;
    Document doc;
    Once once;
    std::optional<Receipt> outcome;
    Values result{};
    bool reopened=false;
    Impl(const Instance& i,const Plan& p,Guard g)
        :plan(validated(p)),doc(i,std::move(g),plan,plan.original) {
        doc.read(Stage::loaded);
    }
};
Job::Job(const Instance& i,const Plan& p,Guard g):impl(std::make_unique<Impl>(i,p,std::move(g))) {}
Job::~Job()=default;
Values Job::read() const {
    check(!impl->reopened && impl->outcome!=Receipt::unknown,"terminal");
    return impl->doc.read(impl->outcome?Stage::afterStore:Stage::loaded);
}
std::optional<Receipt> Job::outcome() const noexcept { return impl->outcome; }
Receipt Job::replaceOnce(Edit edit) noexcept {
    auto& d=impl->doc;
    Reference<table::XCell> input;
    auto receipt=impl->once.run([&] {
        if(edit!=impl->plan.edit) return false;
        d.read(Stage::beforeEdit,&input);
        return input.is();
    },[&] {
        impl->outcome=Receipt::unknown;
        input->setValue(edit.after);
        query<sheet::XCalculatable>(d.model)->calculate();
        d.read(Stage::beforeStore);
        d.file->store();
    },[&] {
        check(d.owns(Stage::afterStore),"store authorization");
        auto saved=bytes(d.instance.path);
        if(saved==d.expectedBytes) return false;
        d.expectedBytes=std::move(saved);
        impl->result=d.read(Stage::afterStore);
        return true;
    });
    if(receipt==Receipt::stored) impl->outcome=receipt;
    return receipt;
}
Values Job::reopen(const Instance& i,Guard g) {
    const auto& old=impl->doc.instance;
    check(!impl->reopened && impl->outcome==Receipt::stored && i.pid!=old.pid &&
          i.pipe!=old.pipe && i.path==old.path,"fresh instance");
    impl->reopened=true;
    Document fresh(i,std::move(g),impl->plan,impl->doc.expectedBytes);
    auto result=fresh.read(Stage::loaded);
    check(result==impl->result && fresh.read(Stage::loaded)==result,"reopen");
    return result;
}
}
