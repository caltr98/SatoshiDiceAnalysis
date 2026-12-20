// Reuse the journal within-estimator, cluster correction and reporting.
#define main original_model_main
#include "../previous/src/model.cpp"
#undef main

static void analyze_raise(const string& path, const string& output) {
    Engine db;
    Report report(output);
    report.publish(output+",raise,",run(db,path,"raise"));
}

int main(int argc, char** argv) {
    if (argc!=3) return 2;
    return guarded([&]{analyze_raise(argv[1],argv[2]);});
}
