#include "mp573_dk.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
// usage: ntp <fs> <P1> < volts(double) ; writes doubles; ns/sample to stderr
int main(int c, char** v) {
    double fs = atof(v[1]), x = atof(v[2]); std::vector<double> in; double s;
    while (fread(&s, 8, 1, stdin) == 1) in.push_back(s);
    gmkdk::Model m; m.prepare(mp573::cfg_LINE30, fs, &x); std::vector<double> y(in.size());
    auto t0 = std::chrono::steady_clock::now();
    for (size_t i = 0; i < in.size(); ++i) y[i] = m.process(in[i]);
    double ns = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count() / in.size();
    fwrite(y.data(), 8, y.size(), stdout); fprintf(stderr, "%.1f ns/spl fails %ld\n", ns, m.fails);
}
