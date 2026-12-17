#include <bits/stdc++.h>
using namespace std;

using ll = long long;
using ld = long double;

#define all(a) begin(a), end(a)
#define len(a) int((a).size())

void solve(int /* test_num */) {
    int n;
    cin >> n;
    map<int, int> where;
    for (int i = 0; i < n; i++) {
        int x;
        cin >> x;
        where[x] = i;
    }

    vector<int> p(n);
    bool fail = false;
    for (int i = 0; i < n; i++) {
        int x;
        cin >> x;

        if (where.count(x)) {
            p[i] = where[x];
        } else {
            fail = true;
        }
    }

    if (fail) {
        cout << "NO\n";
        return;
    }

    int cycles = 0;
    vector<bool> used(n);
    for (int i = 0; i < n; i++) {
        if (used[i]) {
            continue;
        }

        cycles++;
        for (int j = i; !used[j]; j = p[j]) {
            used[j] = true;
        }
    }

    if (n % 2 == cycles % 2) {
        cout << "YES\n";
    } else {
        cout << "NO\n";
    }
}

int main() {
    cin.tie(nullptr)->sync_with_stdio(false);

    int tests;
    cin >> tests;
    for (int test_num = 1; test_num <= tests; test_num++) {
        solve(test_num);
    }
}