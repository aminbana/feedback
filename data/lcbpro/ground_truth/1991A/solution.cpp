#include <iostream>
#include <vector>
#include <algorithm>
#include <map>
#include <cassert>
#include <cmath>
#include <random>
#include <set>
#include <array>
#include <queue>
#include <bitset>
#include <unordered_map>

using namespace std;
#define ll long long

inline void solve() {
    int n;
    cin >> n;
    int ans = 0;
    for (int i = 0; i < n; ++i) {
        int x;
        cin >> x;
        if (i % 2 == 0) ans = max(ans, x);
    }
    cout << ans << "\n";
}

signed main() {
    if (1) {
        ios_base::sync_with_stdio(false);
        cin.tie(nullptr);
        cout.tie(nullptr);
    }
    if (1) {
        int t = 1;
        cin >> t;
        while (t--) {
            solve();
        }
    }
}

/*

 */