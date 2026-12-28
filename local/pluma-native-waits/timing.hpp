struct Span {
    const char* part;
    Clock::time_point begin, end;
};
struct Timeline {
    std::vector<Span> spans;
    Clock::time_point start;
    Timeline() {
        spans.reserve(256);
        start=Clock::now();
    }
    template<class F> auto record(const char* part,F f) {
        auto begin=Clock::now();
        auto reply=f();
        spans.push_back({part,begin,Clock::now()});
        return reply;
    }
    bool finished=false;
    ~Timeline() {
        if (!finished) finish(false);
    }
    void finish(bool complete=true) {
        finished=true;
        auto stop=Clock::now();
        auto ns=[&](auto t){return std::chrono::duration_cast<std::chrono::nanoseconds>(t-start).count();};
        if (complete) std::cout<<"task_us "<<ns(stop)/1000<<'\n';
        for(auto s:spans) std::cout<<"span "<<s.part<<" "<<ns(s.begin)<<" "<<ns(s.end)<<'\n';
        std::cout<<(complete?"task_ns ":"partial_ns ")<<ns(stop)<<'\n';
    }
};
