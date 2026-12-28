#include <X11/Xatom.h>
// Disposable Xvfb only. The simulator and editor are separate X clients.
// No X11 code is linked into the background client.
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/XTest.h>
#include <X11/extensions/Xfixes.h>
#include <fstream>
#include <iostream>
#include <filesystem>
#include <sys/wait.h>
#include <unistd.h>

namespace fs=std::filesystem;
void require(bool ok,const char* why) {
    if(!ok) { std::cerr<<why<<std::endl; std::exit(1); }
}
unsigned long property(Display* d,Window w,Atom a) {
    Atom type;
    int format;
    unsigned long count,left;
    unsigned char* data=nullptr;
    require(XGetWindowProperty(d,w,a,0,1,False,XA_WINDOW,&type,&format,&count,&left,&data)==Success,"property");
    auto value=count==1?*reinterpret_cast<unsigned long*>(data):0;
    XFree(data);
    return value;
}
void type() {
    auto d=XOpenDisplay(nullptr);
    require(d,"simulator");
    std::string expected;
    std::string pattern="hello ";
    while(!fs::exists("done")) {
        char k=pattern[expected.size()%pattern.size()];
        auto code=XKeysymToKeycode(d,k);
        require(code && XTestFakeKeyEvent(d,code,True,0) && XTestFakeKeyEvent(d,code,False,0),"typing");
        XSync(d,False);
        expected+=k;
        usleep(5000);
    }
    std::ofstream("expected")<<expected;
    XCloseDisplay(d);
}
int main() {
    require(fs::exists("/.dockerenv") && !fs::exists("/sys/class/net/eth0") &&
            getenv("DISPLAY") && std::string(getenv("DISPLAY")).starts_with(":") &&
            getenv("KOKU_DISPOSABLE_XVFB"),"guest only");
    auto d=XOpenDisplay(nullptr);
    require(d,"editor");
    auto root=DefaultRootWindow(d);
    auto atom=[&](const char* name){return XInternAtom(d,name,False);};
    require(property(d,root,atom("_NET_SUPPORTING_WM_CHECK")),"window manager");
    auto active=atom("_NET_ACTIVE_WINDOW"),clip=atom("CLIPBOARD");
    auto win=XCreateSimpleWindow(d,root,0,0,560,180,0,0,0xffffff);
    XStoreName(d,win,"Generated notes");
    XMapWindow(d,win);
    XEvent activation{};
    activation.xclient.type=ClientMessage;
    activation.xclient.window=win;
    activation.xclient.message_type=active;
    activation.xclient.format=32;
    activation.xclient.data.l[0]=2;
    XSendEvent(d,root,False,SubstructureRedirectMask|SubstructureNotifyMask,&activation);
    auto focused=[&] {
        Window w;
        int revert;
        XGetInputFocus(d,&w,&revert);
        return w==win && property(d,root,active)==win;
    };
    while(!focused()) usleep(5000);
    XSetSelectionOwner(d,clip,win,CurrentTime);
    std::string clipboard="guest-clipboard";
    auto payload=atom("GUEST_PAYLOAD");
    auto readClipboard=[&] {
        XConvertSelection(d,clip,XA_STRING,payload,win,CurrentTime);
        XEvent event;
        XIfEvent(d,&event,[](Display*,XEvent* e,XPointer)->Bool {
            return e->type==SelectionRequest || e->type==SelectionNotify;
        },nullptr);
        require(event.type==SelectionRequest && event.xselectionrequest.requestor==win &&
                event.xselectionrequest.target==XA_STRING,"clipboard request");
        XChangeProperty(d,win,payload,XA_STRING,8,PropModeReplace,
                        reinterpret_cast<const unsigned char*>(clipboard.data()),clipboard.size());
        XEvent reply{};
        reply.xselection={SelectionNotify,0,True,d,win,clip,XA_STRING,payload,CurrentTime};
        XSendEvent(d,win,False,0,&reply);
        XIfEvent(d,&event,[](Display*,XEvent* e,XPointer)->Bool {
            return e->type==SelectionNotify;
        },nullptr);
        Atom type;
        int format;
        unsigned long count,left;
        unsigned char* data=nullptr;
        require(XGetWindowProperty(d,win,payload,0,64,True,XA_STRING,&type,&format,
                                   &count,&left,&data)==Success && data && !left &&
                std::string(reinterpret_cast<char*>(data),count)==clipboard,"clipboard bytes");
        XFree(data);
    };
    readClipboard();
    int base,err;
    require(XFixesQueryExtension(d,&base,&err),"XFixes");
    XFixesSelectSelectionInput(d,win,clip,XFixesSetSelectionOwnerNotifyMask);
    XSelectInput(d,root,PropertyChangeMask);
    XSelectInput(d,win,KeyPressMask|FocusChangeMask|PointerMotionMask);
    auto pointer=[&] {
        Window r,c;
        int x,y,u,v;
        unsigned mask;
        require(XQueryPointer(d,root,&r,&c,&x,&y,&u,&v,&mask),"pointer");
        return std::pair(x,y);
    };
    auto initial=pointer();
    XSync(d,False);
    auto child=fork();
    require(child>=0,"fork");
    if(!child) { close(ConnectionNumber(d)); type(); _exit(0); }
    std::string text;
    std::ofstream output("foreground");
    int samples=0;
    auto gc=DefaultGC(d,DefaultScreen(d));
    while(true) {
        bool finished=fs::exists("expected");
        XSync(d,False);
        while(XPending(d)) {
            XEvent e;
            XNextEvent(d,&e);
            require(e.type!=FocusIn && e.type!=FocusOut,"focus event");
            require(e.type!=PropertyNotify || e.xproperty.atom!=active,"active window changed");
            require(e.type!=base+XFixesSelectionNotify && e.type!=SelectionClear,"clipboard changed");
            require(e.type!=MotionNotify,"motion");
            if(e.type==KeyPress) {
                char key[8];
                require(XLookupString(&e.xkey,key,sizeof key,nullptr,nullptr)==1,"key");
                text+=key[0];
                output<<key[0]<<std::flush;
                auto line=(text.size()-1)/72;
                if(line%8==0 && text.size()%72==1) XClearWindow(d,win);
                XDrawString(d,win,gc,16+7*((text.size()-1)%72),20+20*(line%8),key,1);
                if(text.size()==3) std::ofstream("ready")<<"ready";
            }
        }
        require(focused() && pointer()==initial && XGetSelectionOwner(d,clip)==win,"interference");
        readClipboard();
        ++samples;
        if(finished) break;
        usleep(2000);
    }
    int status;
    require(waitpid(child,&status,0)==child && status==0,"simulator exit");
    std::ifstream expected("expected"),actual("foreground");
    std::string a,b;
    std::getline(expected,a);
    std::getline(actual,b);
    require(a==text && b==a && a.size()>3,"foreground bytes");
    std::cout<<"PASS bytes="<<a.size()<<" samples="<<samples<<" focus_events=0 active_changes=0 pointer="
             <<initial.first<<","<<initial.second<<" clipboard_owner_and_payload=stable\n";
    XCloseDisplay(d);
}
