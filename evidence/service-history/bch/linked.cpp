#include "../driver.hpp"

void reconcile(History& history) {
    history.step("linked-input");
    history.step("linked-checks");
    history.step("linked-tail");
    history.step("linked-events");
    history.step("linked-reports");
}

int main() try {
    History history("bch");
    reconcile(history);
    history.show("FROM 'history/bch/linked-totals.csv' ORDER BY population");
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
