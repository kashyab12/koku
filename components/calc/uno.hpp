#pragma once
#include <stdexcept>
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
#include <com/sun/star/frame/XStorable.hpp>
#include <com/sun/star/sheet/FormulaResult.hpp>
#include "once.hpp"

namespace mako::calc {
namespace detail {


using namespace com::sun::star;
using uno::Reference;
using rtl::OUString;
using std::string;

inline void check(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}
template<class T> Reference<T> query(const auto& obj) {
    return Reference<T>(obj,uno::UNO_QUERY_THROW);
}
inline auto single(const Reference<container::XEnumeration>& items) {
    auto item=items->nextElement();
    check(!items->hasMoreElements(),"multiple objects");
    return item;
}
inline string field(const OUString& value) {
    check(value.getLength()>0 && value.getLength()<=128,"length");
    string s;
    for(int i=0;i<value.getLength();++i) {
        check(value[i]>=32 && value[i]<=126,"non-ascii");
        s+=char(value[i]);
    }
    return s;
}
inline Reference<frame::XDesktop> connect(const string& pipe) {
    check(pipe.size()==36 && pipe.starts_with("calc") &&
          pipe.find_first_not_of("0123456789abcdef",4)==string::npos,"pipe");
    auto context=cppu::defaultBootstrap_InitialComponentContext();
    auto resolver=bridge::UnoUrlResolver::create(context);
    auto url="uno:pipe,name="+pipe+";urp;StarOffice.ComponentContext";
    auto remote=query<uno::XComponentContext>(resolver->resolve(OUString::createFromAscii(url.c_str())));
    return query<frame::XDesktop>(remote->getServiceManager()->createInstanceWithContext(
        OUString::createFromAscii("com.sun.star.frame.Desktop"),remote));
}
struct Handles {
    Reference<frame::XModel2> model;
    Reference<frame::XController> controller;
    Reference<frame::XFrame> frame;
    Reference<awt::XWindow> window;
    Identity identity;
    bool operator==(const Handles&) const = default;
};
inline Handles identify(const Reference<frame::XDesktop>& desk) {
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
    return {m,c,f,w,{field(m->getURL()),field(query<frame::XTitle>(f)->getTitle()),
                     std::to_string(x.WindowHandle),field(uid)}};
}
}
}
