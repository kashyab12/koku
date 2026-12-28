#include "listener.hpp"
#include "background.hpp"
#include "../../../../components/calc/uno.hpp"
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
void valid(int n) { check(n>=1 && n<=999999,"positive generated integer"); }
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
    string original;
    string inode;
    Reference<frame::XDesktop> desk;
    Reference<frame::XModel2> model;
    Reference<frame::XStorable> file;
    Reference<table::XCell> input, formula;

    bool owns(Stage stage) const {
        if(!guard(instance,stage)) return false;
        auto path=std::filesystem::path(instance.path);
        auto lock=path.parent_path()/(".~lock."+path.filename().string()+"#");
        auto status=std::filesystem::symlink_status(lock);
        if(stage==Stage::emptyDesktop ? std::filesystem::exists(status)
                                      : !std::filesystem::is_regular_file(status)) return false;
        return detail_linux::listener(instance)==inode &&
            (stage==Stage::afterStore || bytes(instance.path)==original);
    }
    Document(const Instance& i, Guard g, string expected)
        :instance(i),guard(std::move(g)),original(std::move(expected)) {
        check(i.ownership==Ownership::exclusiveGenerated && i.pid>1 && guard,"private instance required");
        check(guard(instance,Stage::emptyDesktop),"host ownership");
        inode=detail_linux::listener(i);
        check(!inode.empty() && owns(Stage::emptyDesktop),"headless listener or file");
        desk=connect(i.pipe);
        check(!desk->getComponents()->createEnumeration()->hasMoreElements() &&
              !desk->getCurrentComponent().is() &&
              query<frame::XFramesSupplier>(desk)->getFrames()->getCount()==0 &&
              owns(Stage::emptyDesktop),"occupied desktop");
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
        file=query<frame::XStorable>(model);
        auto sheets=query<sheet::XSpreadsheetDocument>(model)->getSheets();
        auto names=sheets->getElementNames();
        check(names.getLength()==1 && names[0]==str("Private"),"sheet");
        auto sheet=query<sheet::XSpreadsheet>(sheets->getByName(names[0]));
        input=sheet->getCellByPosition(0,0);
        formula=sheet->getCellByPosition(1,0);
        check(owns(Stage::loaded),"loaded guard");
    }
    Values read() const {
        auto url=str(("file://"+instance.path).c_str());
        check(query<frame::XModel2>(single(desk->getComponents()->createEnumeration()))==model &&
              model->getURL()==url && file->hasLocation() && file->getLocation()==url &&
              !file->isReadonly(),"identity");
        auto a=input->getValue();
        sal_Int32 type{};
        check(input->getType()==table::CellContentType_VALUE && !input->getError() &&
              a>=1 && a<=999999 && int(a)==a &&
              formula->getType()==table::CellContentType_FORMULA &&
              formula->getFormula()==str("=A1*2") && !formula->getError() &&
              (query<beans::XPropertySet>(formula)->getPropertyValue(str("FormulaResultType2"))>>=type) &&
              type==sheet::FormulaResult::VALUE && formula->getValue()==a*2,"values");
        return {int(a),int(a*2),bool(query<util::XModifiable>(model)->isModified())};
    }
};
}
string generated(int initial) {
    valid(initial);
    return R"(<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 office:mimetype="application/vnd.oasis.opendocument.spreadsheet" office:version="1.2">
<office:body><office:spreadsheet><table:table table:name="Private"><table:table-row>
<table:table-cell office:value-type="float" office:value=")"+std::to_string(initial)+R"("/>
<table:table-cell table:formula="of:=[.A1]*2" office:value-type="float" office:value=")"+
        std::to_string(initial*2)+R"("/>
</table:table-row></table:table></office:spreadsheet></office:body></office:document>)";
}
struct Job::Impl {
    Document doc;
    Once once;
    std::optional<Receipt> outcome;
    Values initial;
    string saved;
    Values result{};
    bool reopened=false;
    Impl(const Instance& i,int n,Guard g):doc(i,std::move(g),generated(n)),initial{n,n*2,false} {
        check(doc.read()==initial,"initial");
    }
};
Job::Job(const Instance& i,int n,Guard g):impl(std::make_unique<Impl>(i,n,std::move(g))) {}
Job::~Job()=default;
Values Job::read() const { return impl->doc.read(); }
std::optional<Receipt> Job::outcome() const noexcept { return impl->outcome; }
Receipt Job::replaceOnce(int value) noexcept {
    auto& d=impl->doc;
    auto receipt=impl->once.run([&] {
        valid(value);
        return value!=impl->initial.input && d.read()==impl->initial &&
               d.owns(Stage::beforeEdit) && d.read()==impl->initial;
    },[&] {
        impl->outcome=Receipt::unknown;
        d.input->setValue(value);
        query<sheet::XCalculatable>(d.model)->calculate();
        Values edited{value,value*2,true};
        check(d.read()==edited && d.owns(Stage::beforeStore) && d.read()==edited,"edit");
        d.file->store();
    },[&] {
        Values clean{value,value*2,false};
        if(d.read()!=clean || !d.owns(Stage::afterStore)) return false;
        auto saved=bytes(d.instance.path);
        if(saved==d.original || d.read()!=clean || bytes(d.instance.path)!=saved) return false;
        impl->result=clean;
        impl->saved=std::move(saved);
        return true;
    });
    if(receipt==Receipt::stored) impl->outcome=receipt;
    return receipt;
}
Values Job::reopen(const Instance& i,Guard g) {
    const auto& old=impl->doc.instance;
    check(!impl->reopened && !impl->saved.empty() && i.pid!=old.pid &&
          i.pipe!=old.pipe && i.path==old.path,"fresh instance");
    impl->reopened=true;
    Document fresh(i,std::move(g),impl->saved);
    auto result=fresh.read();
    check(result==impl->result && fresh.owns(Stage::loaded) && fresh.read()==result,"reopen");
    return result;
}
}
