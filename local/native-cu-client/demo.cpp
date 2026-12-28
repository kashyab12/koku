#include "fixture.hpp"
#include <iostream>

using namespace native_cu;
static void expect(bool ok) {
    if (!ok) throw std::runtime_error("Fixture state did not match plan");
}

int main(int argc, char** argv) try {
    if (argc != 2) return 2;
    Fixture worker(argv[1]);
    Client client(worker);
    expect(client.bind(42, "Fixture").status == MD_OK);
    const auto tree = client.tree(128);
    expect(tree.status == MD_OK && std::string(tree.data.begin(), tree.data.end()) ==
           R"([{"role":"label","name":"op"}])");
    // The fake exposes the last operation, not document contents.
    Condition before{"label", "op", "0"};
    for (auto op : {MD_KEY, MD_TEXT, MD_PRESS}) {
        const auto observed = client.probe(before);
        expect(observed.status == MD_OK);
        Condition target = op == MD_PRESS ? Condition{"button", "Go"}
            : Condition{{}, {}, op == MD_KEY ? "Control+A" : "draft"};
        Condition after{"label", "op", std::to_string(op)};
        Step plan[]{ {observed.generation, op, before, after, target} };
        const auto receipt = client.run(plan);
        std::cout << "op=" << op << " status=" << receipt.status << " cause=" << receipt.cause
                  << " verified=" << receipt.verified << " generation=" << receipt.generation << '\n';
        expect(receipt.status == MD_OK && receipt.verified == 1);
        before = after;
    }
    expect(client.probe({"label", "count", "3"}).status == MD_OK);
    expect(client.close().status == MD_OK);
    std::cout << "PASS select, type, press (fake only)\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
