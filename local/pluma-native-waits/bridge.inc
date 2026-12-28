struct Cua {
    Channel stream;
    Child child;
    Cua() {
        Actions actions;
        actions.connect(stream,0,1);
        char exe[]="/usr/bin/python3", path[]="local/pluma-native-paired/cua.py";
        char* args[]{exe,path,nullptr};
        child.start(args,&actions);
        stream.parent();
        call("");
    }
    void call(std::string request) {
        auto end=Clock::now()+std::chrono::seconds(20);
        if (!request.empty()) {
            request+='\n';
            stream.transfer(std::span<const uint8_t>(reinterpret_cast<const uint8_t*>(request.data()),request.size()),end);
        }
        uint8_t reply[1]{};
        stream.transfer(std::span<uint8_t>(reply),end);
        check(reply[0]=='Y',"CUA response");
    }
};
void stage(std::string what) { std::cout<<"stage "<<what<<'\n'; }
void diagnostic(Editor& e) {
    std::cout<<"failure snapshot title="<<name(e.win)<<" target=["<<contents(e.focus)
             <<"] disk=["<<disk(target)<<"] sibling=["<<contents(e.other)<<"] disk=["<<disk(sibling)<<"]\n";
}
void compare(Editor& e,std::string& expected,std::string keys) {
    Cua driver;
    std::string title=e.clean,saved=expected;
    stage("bind");
    Timeline t;
    t.record("bind",[&]{ driver.call("bind "+std::to_string(e.app.pid)+" "+title); return 0; });
    for(char ch:keys) {
        std::string key=ch=='!'?"Control+s":std::string(1,ch);
        stage("observe "+key);
        t.record("read",[&]{ driver.call("read "+expected.substr(0,expected.find('\n'))); return 0; });
        stage("before "+key);
        t.record("audit",[&]{ e.audit(title,expected,saved); return 0; });
        stage("send "+key);
        t.record("run",[&]{ driver.call(ch=='z'?"stale q":"key "+key); return 0; });
        std::cout<<"CUA "<<key<<(ch=='z'?" stale_element_token":" ok")<<'\n';
        if(ch=='!') { saved=expected; title=e.clean; }
        else if(ch!='z') { expected.insert(expected.find("order "),key); title="*"+e.clean; }
        stage("after "+key);
        t.record("audit",[&]{ e.audit(title,expected,saved); return 0; });
    }
    t.finish();
    stage("close");
    driver.call("exit done");
}
