// One persistent connection per disposable Calc instance. No dispatch or setters.
#include <cppuhelper/bootstrap.hxx>
#include <com/sun/star/bridge/UnoUrlResolver.hpp>
#include <com/sun/star/awt/XSystemDependentWindowPeer.hpp>
#include <com/sun/star/awt/SystemDependentXWindow.hpp>
#include <com/sun/star/beans/XPropertySet.hpp>
#include <com/sun/star/frame/XDesktop.hpp>
#include <com/sun/star/frame/XFramesSupplier.hpp>
#include <com/sun/star/container/XNamed.hpp>
#include <com/sun/star/frame/XModel2.hpp>
#include <com/sun/star/frame/XTitle.hpp>
#include <com/sun/star/lang/XServiceInfo.hpp>
#include <com/sun/star/sheet/XSpreadsheetDocument.hpp>
#include <com/sun/star/sheet/XSpreadsheetView.hpp>
#include <com/sun/star/sheet/XCellAddressable.hpp>
#include <com/sun/star/sheet/XCellRangeAddressable.hpp>
#include <com/sun/star/text/XTextRange.hpp>
#include <com/sun/star/util/XModifiable.hpp>
#include <com/sun/star/view/XSelectionSupplier.hpp>
#include <iostream>
#include <sstream>
#include <stdexcept>

using namespace com::sun::star;
using uno::Reference;
using rtl::OUString;
using std::string;

void check(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}
template<class T> Reference<T> query(const auto& obj) {
    return Reference<T>(obj,uno::UNO_QUERY_THROW);
}
auto single(const Reference<container::XEnumeration>& items) {
    auto item=items->nextElement();
    check(!items->hasMoreElements(),"multiple objects");
    return item;
}
string field(const OUString& value) {
    check(value.getLength()>0 && value.getLength()<=128,"length");
    string s;
    for(int i=0;i<value.getLength();++i) {
        check(value[i]>=32 && value[i]<=126,"non-ascii");
        s+=char(value[i]);
    }
    return s;
}
Reference<frame::XDesktop> connect(const string& pipe) {
    check(pipe.size()==36 && pipe.starts_with("calc") &&
          pipe.find_first_not_of("0123456789abcdef",4)==string::npos,"pipe");
    auto context=cppu::defaultBootstrap_InitialComponentContext();
    auto resolver=bridge::UnoUrlResolver::create(context);
    auto url="uno:pipe,name="+pipe+";urp;StarOffice.ComponentContext";
    auto remote=query<uno::XComponentContext>(resolver->resolve(OUString::createFromAscii(url.c_str())));
    return query<frame::XDesktop>(remote->getServiceManager()->createInstanceWithContext(
        OUString::createFromAscii("com.sun.star.frame.Desktop"),remote));
}
struct Identity {
    Reference<frame::XModel2> model;
    Reference<frame::XController> controller;
    Reference<frame::XFrame> frame;
    Reference<awt::XWindow> window;
    string fields;
    bool operator==(const Identity&) const = default;
};
Identity identify(const Reference<frame::XDesktop>& desk) {
    auto m=query<frame::XModel2>(single(desk->getComponents()->createEnumeration()));
    check(query<lang::XServiceInfo>(m)->supportsService(
        OUString::createFromAscii("com.sun.star.sheet.SpreadsheetDocument")) &&
        query<frame::XModel2>(desk->getCurrentComponent())==m,"document");
    auto c=query<frame::XController>(single(m->getControllers()));
    auto f=query<frame::XFrame>(c->getFrame());
    auto frames=query<frame::XFramesSupplier>(desk)->getFrames();
    check(m->getCurrentController()==c && query<frame::XModel2>(c->getModel())==m &&
          f->getController()==c && frames->getCount()==1 &&
          query<frame::XFrame>(frames->getByIndex(0))==f &&
          desk->getCurrentFrame()==f && f->isActive(),"controller");
    auto w=f->getContainerWindow();
    awt::SystemDependentXWindow x;
    check((query<awt::XSystemDependentWindowPeer>(w)->getWindowHandle({},6)>>=x)
          && x.WindowHandle>0,"X11");
    OUString uid;
    check(query<beans::XPropertySet>(m)->getPropertyValue(
        OUString::createFromAscii("RuntimeUID"))>>=uid,"uid");
    return {m,c,f,w,field(m->getURL())+"\t"+field(query<frame::XTitle>(f)->getTitle())+
                    "\t"+std::to_string(x.WindowHandle)+"\t"+field(uid)};
}

string address(int col,int row) {
    check(col>=0 && col<3 && row>=0 && row<3,"bounds");
    return string(1,"ABC"[col])+std::to_string(row+1);
}
string readBook(const Identity& id) {
    auto sheets=query<sheet::XSpreadsheetDocument>(id.model)->getSheets();
    auto names=sheets->getElementNames();
    check(names.getLength()==2 && field(names[0])=="Order" && field(names[1])=="Other","sheets");
    auto active=query<sheet::XSpreadsheetView>(id.controller)->getActiveSheet();
    auto sel=query<view::XSelectionSupplier>(id.controller)->getSelection();
    auto a=query<sheet::XCellRangeAddressable>(sel)->getRangeAddress();
    check(a.Sheet>=0 && a.Sheet<2 &&
          query<container::XNamed>(active)->getName()==names[a.Sheet],"active sheet");
    auto start=address(a.StartColumn,a.StartRow), end=address(a.EndColumn,a.EndRow);
    if(start==end) {
        auto cell=query<sheet::XCellAddressable>(sel)->getCellAddress();
        check(query<lang::XServiceInfo>(sel)->supportsService(
            OUString::createFromAscii("com.sun.star.sheet.SheetCell")) &&
            cell.Sheet==a.Sheet && cell.Column==a.StartColumn && cell.Row==a.StartRow,"selection");
    }
    std::ostringstream out;
    out<<int(query<util::XModifiable>(id.model)->isModified())<<'\t'<<field(names[a.Sheet])
       <<'\t'<<start<<'\t'<<end;
    for(const auto& name:names) {
        auto tab=query<sheet::XSpreadsheet>(sheets->getByName(name));
        for(int row=0;row<3;++row) for(int col=0;col<3;++col) {
            auto cell=tab->getCellByPosition(col,row);
            bool numeric=row<2 && col<2, derived=numeric && col==1;
            auto kind=derived ? table::CellContentType_FORMULA :
                      numeric ? table::CellContentType_VALUE : table::CellContentType_TEXT;
            check(cell->getType()==kind && !cell->getError(),"cell type/error");
            auto text=field(query<text::XTextRange>(cell)->getString());
            auto formula=field(cell->getFormula());
            check(text.find('=')==string::npos && (derived ? formula.starts_with('=') :
                  formula==text),"formula");
            if(numeric) {
                int value=std::stoi(text);
                check(std::to_string(value)==text && cell->getValue()==value,"cache");
            }
            out<<'\t'<<text<<(derived?formula:"");
        }
    }
    return out.str();
}

int main(int argc,char** argv) try {
    check(argc==2,"pipe required");
    auto desk=connect(argv[1]);
    auto pinned=identify(desk);
    for(string cmd;std::getline(std::cin,cmd);) {
        check(cmd=="verify" || cmd=="read","command");
        check(identify(desk)==pinned,"identity");
        string result=pinned.fields;
        if(cmd=="read") {
            result+="\t"+readBook(pinned);
            check(identify(desk)==pinned,"changed during read");
        }
        std::cout<<result<<std::endl;
    }
    return 0;
} catch(const uno::Exception& e) {
    std::cerr<<"UNO "<<rtl::OUStringToOString(e.Message,RTL_TEXTENCODING_UTF8).getStr()<<'\n';
    return 1;
} catch(const std::exception& e) {
    std::cerr<<"unsupported "<<e.what()<<'\n';
    return 1;
}
