#include "../native-cu-client/fixture.hpp"
#include <atspi/atspi.h>
#include <json-glib/json-glib.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <thread>

using namespace native_cu;
using namespace std::string_literals;
namespace fs = std::filesystem;
void check(bool ok, const char* what) {
    if (!ok) throw std::runtime_error(what);
}

struct Child {
    pid_t pid = -1;
    void start(char** argv, Actions* actions = nullptr) {
        check(!posix_spawn(&pid, argv[0], actions ? &actions->a : nullptr, nullptr, argv, environ), "spawn");
    }
    ~Child() {
        if (pid > 0) {
            kill(pid, SIGTERM);
            while (waitpid(pid, nullptr, 0) < 0 && errno == EINTR) {}
        }
    }
};
struct Worker {
    Channel stream;
    Child child;
    Worker() {
        Actions actions;
        actions.connect(stream, 0, 1);
        char exe[] = "/work/out/worker";
        char* args[]{exe,nullptr};
        check(!setenv("MD_ADAPTER","/work/platform/linux/libmd_linux.so",1), "adapter");
        child.start(args, &actions);
        stream.parent();
    }
    void write(std::span<const uint8_t> b, Clock::time_point end) { stream.transfer(b,end); }
    void read(std::span<uint8_t> b, Clock::time_point end) { stream.transfer(b,end); }
};

std::string take(char* s) {
    std::string value = s ? s : "";
    g_free(s);
    return value;
}
using Node = AtspiAccessible*;
bool has(Node n, AtspiStateType state) {
    auto states = atspi_accessible_get_state_set(n);
    bool value = states && atspi_state_set_contains(states,state);
    if (states) g_object_unref(states);
    return value;
}
std::string name(Node n) { return take(atspi_accessible_get_name(n,nullptr)); }
std::string contents(Node n) {
    auto text = atspi_accessible_get_text_iface(n);
    check(text,"text interface");
    auto value = take(atspi_text_get_text(text,0,-1,nullptr));
    g_object_unref(text);
    if (value.ends_with('\n')) value.pop_back();
    return value;
}
template<class F> void children(Node n, F visit) {
    int count = atspi_accessible_get_child_count(n,nullptr);
    for (int i=0;i<count;i++) {
        auto c = atspi_accessible_get_child_at_index(n,i,nullptr);
        if (c) { visit(c); g_object_unref(c); }
    }
}
template<class F> void until(F ready, const char* what) {
    auto end = Clock::now()+std::chrono::seconds(10);
    do {
        while (g_main_context_iteration(nullptr,FALSE)) {}
        if (ready()) return;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    } while (Clock::now()<end);
    throw std::runtime_error(what);
}
std::string disk(std::string path) {
    std::ifstream f(path);
    check(f.good(),"open file");
    return {std::istreambuf_iterator<char>(f),{}};
}
std::string target, sibling;
const std::string guard = "guard\nprice £72";
struct Editor {
    Child app;
    Node win=nullptr, other=nullptr, focus=nullptr;
    std::string clean;
    Node window() {
        Node found=nullptr;
        auto desktop=atspi_get_desktop(0);
        children(desktop,[&](Node a){
            if (atspi_accessible_get_process_id(a,nullptr)!=unsigned(app.pid)) return;
            children(a,[&](Node w){
                if (atspi_accessible_get_role(w,nullptr)==ATSPI_ROLE_FRAME) {
                    check(!found,"ambiguous window");
                    found=w;
                    g_object_ref(w);
                }
            });
        });
        g_object_unref(desktop);
        return found;
    }
    void scan(Node n, int depth=0) {
        check(depth<50,"depth");
        if (atspi_accessible_get_role(n,nullptr)==ATSPI_ROLE_TEXT && has(n,ATSPI_STATE_EDITABLE)) {
            if (has(n,ATSPI_STATE_FOCUSED)) {
                check(!focus,"ambiguous focus");
                focus=n;
                g_object_ref(n);
            } else if (contents(n)==guard) {
                check(!other,"ambiguous sibling");
                other=n;
                g_object_ref(n);
            }
        }
        children(n,[&](Node c){ scan(c,depth+1); });
    }
    void audit(std::string title,std::string expected,std::string saved) {
        until([&]{return name(win)==title && contents(focus)==expected && disk(target)==saved+"\n";},"target audit");
        auto current=window(); check(!kill(app.pid,0) && current==win && has(win,ATSPI_STATE_ACTIVE),"active window");
        g_object_unref(current);
        check(has(focus,ATSPI_STATE_FOCUSED) && !has(other,ATSPI_STATE_FOCUSED) &&
              contents(other)==guard && disk(sibling)==guard+"\n","focus or sibling");
        std::cout<<"audit "<<app.pid<<" "<<title<<" buffer="<<expected.substr(0,expected.find('\n'))
                 <<" disk="<<saved.substr(0,saved.find('\n'))<<" sibling intact\n";
    }
    ~Editor() { g_clear_object(&win); g_clear_object(&focus); g_clear_object(&other); }
    explicit Editor(std::string expected) {
        char exe[]="/usr/bin/pluma";
        char* args[]{exe,target.data(),sibling.data(),nullptr};
        app.start(args);
        until([&]{
            g_clear_object(&win); g_clear_object(&focus); g_clear_object(&other);
            win=window();
            if (!win || !has(win,ATSPI_STATE_ACTIVE) || !name(win).starts_with("ledger-10.txt")) return false;
            focus=other=nullptr;
            scan(win);
            return focus && other && contents(focus)==expected;
        },"launch");
        clean=name(win);
        audit(clean,expected,expected);
    }
};

Condition parse(const Bytes& data,std::string expected) {
    auto parser=json_parser_new();
    check(json_parser_load_from_data(parser,reinterpret_cast<const char*>(data.data()),data.size(),nullptr),"json");
    auto nodes=json_node_get_array(json_parser_get_root(parser));
    Condition result{};
    for (unsigned i=0;i<json_array_get_length(nodes);++i) {
        auto n=json_array_get_object_element(nodes,i);
        if ("textbox"s!=json_object_get_string_member(n,"role")) continue;
        std::string text=json_object_get_string_member_with_default(n,"value","");
        if (text.find("order ")==std::string::npos) continue;
        check(!result.name && (text==expected || text==expected+"\n"),"tree mismatch");
        result={"focused-textbox",json_object_get_string_member(n,"name"),text};
    }
    g_object_unref(parser);
    check(result.name.has_value(),"editor missing");
    return result;
}
#include "timing.hpp"
// Mirror the Pluma read schedule in editor-task-cost/client_gate.py.
void coalesce(Timeline& t,Client<Worker>& c,bool second) {
    auto start=Clock::now();
    auto cur=t.record("initial",[&]{ c.begin_wait(); return c.receive(); });
    check(cur.status==MD_OK,"generation unavailable");
    int remaining=second?2:1;
    bool quiet=!second;
    while (remaining) {
        auto left=1100-std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-start).count();
        if (left<=0) break;
        auto next=t.record(quiet?"quiet":"change",[&]{ c.begin_wait(cur.generation,quiet && left>48?48:left);
        return c.receive(); });
        if (next.status==MD_TIMEOUT) {
            if (!quiet) break;
            quiet=false;
            continue;
        }
        check(next.status==MD_OK && next.generation>cur.generation,"generation");
        if (!quiet) {
            --remaining;
            quiet=true;
        }
        cur=next;
    }
    std::cout<<"coalesce remaining="<<remaining<<'\n';
}
Reply observe(Timeline& t,Client<Worker>& c) {
    for (int i=0;i<5;++i) {
        auto tree=t.record(i?"refresh":"tree",[&]{ return c.tree(1048576); });
        std::cout<<"TREE "<<tree.status<<" gen="<<tree.generation<<'\n';
        if (tree.status==MD_STALE) continue;
        check(tree.status==MD_OK,"tree");
        return tree;
    }
    throw std::runtime_error("layout");
}
#include "bridge.inc"
void exercise(Editor& e, std::string& expected,std::string keys,bool foreground,bool direct) {
    Worker worker;
    Client c(worker);
    std::string saved=expected,title=e.clean,bound;
    Timeline t;
    for (char ch:keys) {
        bool save=ch=='!';
        std::string key=save?"Control+s":std::string(1,ch);
        stage("bind "+key);
        if (bound!=title) {
            if (!bound.empty()) check(t.record("close",[&]{ return c.close(); }).status==MD_OK,"close");
            auto bind=t.record("bind",[&]{ return foreground?c.bindForeground(e.app.pid,title):c.bind(e.app.pid,title); });
            std::cout<<"bind "<<bind.status<<'\n';
            check(bind.status==MD_OK,"bind");
            bound=title;
        }
        stage("observe "+key);
        if (!direct && title==e.clean && (ch==keys.front() || ch=='l' || ch=='h')) coalesce(t,c,ch!=keys.front());
        auto tree=observe(t,c);
        auto before=parse(tree.data,expected);
        auto next=save?e.clean:"*"+e.clean;
        auto changed=expected;
        if (!save) changed.insert(changed.find("order "),key);
        Condition after{"window-title",next};
        if (next==title) {
            after=before;
            after.expected->insert(after.expected->find("order "),key);
        }
        Step step[]{ {tree.generation,MD_KEY,before,after,{{},{},key}} };
        int want=MD_OK;
        if (!foreground) want=MD_REFUSED;
        if (ch=='z') { step[0].generation=UINT64_MAX; want=MD_STALE; }
        if (ch=='q') { step[0].before.expected="wrong buffer"; want=MD_UNMET; }
        stage("before "+key);
        t.record("audit",[&]{ e.audit(title,expected,saved); return 0; });
        stage("send "+key);
        auto r=t.record("run",[&]{ return c.run(step,5000); });
        std::cout<<"RUN "<<key<<" status="<<r.status<<" cause="<<r.cause<<" verified="<<r.verified<<'\n';
        check((r.cause==0) and r.status==want && r.verified==unsigned(want==MD_OK),"unexpected receipt");
        if (want==MD_OK) {
            title=next;
            expected=changed;
            if (save) saved=changed;
        }
        stage("after "+key);
        t.record("audit",[&]{ e.audit(title,expected,saved); return 0; });
    }
    t.finish(); stage("close");
    check(c.close().status==MD_OK,"close");
}

int main(int argc,char** argv) try {
    std::cout<<std::unitbuf;
    check(argc==4 && getuid()!=0 && fs::exists("/.dockerenv") && fs::current_path()=="/work" &&
          !getenv("MD_EXACT") && getenv("DISPLAY") && getenv("DBUS_SESSION_BUS_ADDRESS"),"fixture");
    for (auto const& dev:fs::directory_iterator("/sys/class/net")) check(dev.path().filename()=="lo","network");
    std::string home=getenv("HOME"), number=argv[1];
    check(home.starts_with("/tmp/tmp.") && number.size()==2,"home or order");
    target=home+"/ledger-10.txt";
    sibling=home+"/ledger-01.txt";
    std::string expected="order "+number+"\nprice £27";
    std::ofstream(target)<<expected<<'\n';
    std::ofstream(sibling)<<guard<<'\n';
    int n=std::stoi(number);
    std::string keys,arm=argv[2],plan=argv[3];
    bool native=arm=="native" || arm=="direct";
    keys+=n/10%2?'w':'e';
    keys+=n%2?'s':'n';
    keys+='!';
    keys+=n>=50?'h':'l';
    keys+=n%3?'a':'b';
    keys+='!';
    check((native || arm=="cua") && (keys==plan || (native && (plan=="x" || plan=="zq")) || (arm=="cua" && plan=="z")),"plan"); stage("launch");
    check(atspi_init()==0,"atspi");
    pid_t first;
    {
        Editor editor(expected);
        first=editor.app.pid;
        stage("startup");
        try {
            if(native) exercise(editor,expected,plan,plan!="x",arm=="direct");
            else compare(editor,expected,plan);
        } catch (...) { diagnostic(editor); throw; }
        stage("stop editor");
    }
    stage("reopen");
    Editor reopened(expected);
    check(reopened.app.pid!=first,"pid");
    stage("screenshot");
    check(!system("scrot \"$HOME/proof.png\""),"screenshot");
    std::cout<<"PASS fresh reopen "<<number<<'\n';
} catch (const std::exception& e) {
    std::cerr<<"STOP "<<e.what()<<'\n';
    return 1;
}
